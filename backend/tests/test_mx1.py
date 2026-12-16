import sys
from pathlib import Path

BACKEND_DIR = Path(__file__).resolve().parents[1]
if str(BACKEND_DIR) not in sys.path:
    sys.path.insert(0, str(BACKEND_DIR))

import numpy as np
from fastapi.testclient import TestClient

from app.agents.claude_adapter import ClaudeAdapter
from app.agents.coordinator_agent import CoordinatorAgent
from app.evaluation.ai_runner import run_ai_episode
from app.evaluation.baseline import run_rule_based_episode
from app.evaluation.comparison import run_paired_evaluation
from app.evaluation.metrics import compute_kpis
from app.main import app
from app.simulator.simulation_engine import SimulationEngine


def test_machine_degradation_and_ai4i_breakdown():
    eng = SimulationEngine(run_id="TEST-DEG", seed=7, mode="ai_multi_agent", horizon_hours=24.0)
    m2 = eng.factory.machines["M2"]
    initial_wear = m2.operating_condition.tool_wear_min
    rng = np.random.Generator(np.random.PCG64(7))
    m2.twf_threshold_min = 210.0

    failure = None
    for _ in range(40):
        failure = m2.step_degradation(
            quality_tier="H",
            duration_hr=0.5,
            rng=rng,
            nominal_air_temp=300.6,
            nominal_process_temp=309.9,
            nominal_rpm=1460.0,
            nominal_torque=45.0,
        )
        if failure:
            break

    assert m2.operating_condition.tool_wear_min > initial_wear
    assert m2.degradation_level > 34.0
    assert failure in ("TWF", "OSF", "HDF", "PWF", "RNF")


def test_safety_lockout_prevents_job_execution_and_override():
    eng = SimulationEngine(run_id="TEST-LOCK", seed=12, mode="ai_multi_agent", horizon_hours=12.0)
    ok, msg = eng.validate_and_execute_action(
        "Maintenance Agent", "trigger_safety_lockout", {"machine_id": "M1", "reason": "Overtemp trip"}
    )
    assert ok is True
    m1 = eng.factory.machines["M1"]
    assert m1.safety_lockout is True
    assert m1.status == "Safety Lockout"
    can_run, _ = m1.can_process_job()
    assert can_run is False

    # Attempt illegal override -> must be rejected
    ok_ov, msg_ov = eng.validate_and_execute_action(
        "Coordinator Agent", "override_safety_lockout", {"machine_id": "M1"}
    )
    assert ok_ov is False

    # Step simulation -> M1 must process 0 units while locked out
    eng.step(2.0)
    assert m1.units_processed == 0


def test_material_constraints_and_negative_inventory_prevention():
    eng = SimulationEngine(run_id="TEST-MAT", seed=15, mode="ai_multi_agent", horizon_hours=12.0)
    coil = eng.factory.inventory.materials["MAT-COIL"]
    coil.on_hand = 5.0
    coil.reserved = 0.0

    # Try reserving for ORD-1001 which needs 18 MAT-COIL -> must fail & stay non-negative
    ok, msg = eng.validate_and_execute_action("Materials Agent", "reserve_material", {"order_id": "ORD-1001"})
    assert ok is False
    assert "Insufficient" in msg
    assert coil.on_hand >= 0.0
    assert coil.available >= 0.0

    ok_c, _ = coil.consume_reserved(10.0)
    assert ok_c is False
    assert coil.on_hand == 5.0


def test_quality_hold_prevents_dispatch_until_reworked():
    eng = SimulationEngine(run_id="TEST-QA", seed=21, mode="ai_multi_agent", horizon_hours=12.0)
    order = eng.factory.orders["ORD-1001"]
    order.status = "Ready to Dispatch"
    order.good_qty = order.quantity
    order.lot_status = "Passed"

    ok_hold, _ = eng.validate_and_execute_action(
        "Quality Agent", "hold_production_lot", {"order_id": "ORD-1001", "reason": "Defect spike"}
    )
    assert ok_hold is True
    assert order.lot_status == "Held"

    # Dispatch must be rejected while Held
    ok_disp, msg_disp = eng.validate_and_execute_action(
        "Scheduling Agent", "dispatch_order", {"order_id": "ORD-1001"}
    )
    assert ok_disp is False
    assert "Quality Hold" in msg_disp

    # Rework & release -> then dispatch succeeds
    ok_rel, _ = eng.validate_and_execute_action(
        "Quality Agent", "release_production_lot", {"order_id": "ORD-1001", "rework_completed": True}
    )
    assert ok_rel is True
    ok_disp2, _ = eng.validate_and_execute_action(
        "Scheduling Agent", "dispatch_order", {"order_id": "ORD-1001"}
    )
    assert ok_disp2 is True
    assert order.status == "Dispatched"


def test_agent_permissions_enforced_in_backend():
    eng = SimulationEngine(run_id="TEST-PERM", seed=9, mode="ai_multi_agent", horizon_hours=8.0)
    # Maintenance agent cannot dispatch orders
    ok1, msg1 = eng.validate_and_execute_action("Maintenance Agent", "dispatch_order", {"order_id": "ORD-1001"})
    assert ok1 is False
    assert "Permission denied" in msg1

    # Materials agent cannot schedule maintenance
    ok2, msg2 = eng.validate_and_execute_action("Materials Agent", "schedule_maintenance", {"machine_id": "M2"})
    assert ok2 is False
    assert "Permission denied" in msg2


def test_coordinator_conflict_resolution_and_logging():
    claude = ClaudeAdapter()
    coord = CoordinatorAgent(claude)
    eng = SimulationEngine(
        run_id="TEST-COORD",
        seed=5,
        mode="ai_multi_agent",
        horizon_hours=12.0,
        controller_callback=lambda e: coord.tick(e, use_claude_api=False),
    )
    # Force moderate wear on M2 while assigning urgent ORD-1001 to M2
    m2 = eng.factory.machines["M2"]
    m2.operating_condition.tool_wear_min = 160.0
    m2.health_score = 45.0
    m2.failure_probability = 0.24
    m2.current_job = "ORD-1001"
    eng.factory.orders["ORD-1001"].due_time_hr = 3.5

    coord.tick(eng, use_claude_api=False)
    assert len(coord.proposals_log) > 0
    assert len(coord.decisions_log) > 0
    # Verify M2 conflict decision was logged with explicit reason
    m2_decisions = [d for d in coord.decisions_log if d["action_params"].get("machine_id") == "M2"]
    assert len(m2_decisions) >= 1
    assert m2_decisions[0]["conflict_group"] is not None


def test_simulation_reproducibility_same_seed():
    r1 = run_ai_episode(seed=42, horizon_hours=48.0)
    r2 = run_ai_episode(seed=42, horizon_hours=48.0)
    assert r1["kpis"] == r2["kpis"]
    assert len(r1["decisions"]) == len(r2["decisions"])

    b1 = run_rule_based_episode(seed=42, horizon_hours=48.0)
    b2 = run_rule_based_episode(seed=42, horizon_hours=48.0)
    assert b1["kpis"] == b2["kpis"]


def test_paired_evaluation_workflow_and_kpis():
    report = run_paired_evaluation(num_seeds=10, start_seed=1, horizon_hours=48.0)
    assert report["num_seeds"] == 10
    assert len(report["paired_runs"]) == 10
    assert report["summary"]["hard_constraint_violations"] == 0
    assert "ci_low" in report["summary"]["otif_diff_stats"]
    assert "ci_high" in report["summary"]["cost_diff_stats"]


def test_api_auth_simulation_and_replay():
    with TestClient(app) as client:
        # Unauthenticated request rejected
        unauth = client.get("/api/factory/overview")
        assert unauth.status_code == 401

        # Login with demo operator
        res = client.post(
            "/api/auth/login",
            json={"email": "operator@mx1-factory.local", "password": "MX1Control!2026"},
        )
        assert res.status_code == 200
        token = res.json()["access_token"]
        headers = {"Authorization": f"Bearer {token}"}

        ov = client.get("/api/factory/overview", headers=headers)
        assert ov.status_code == 200
        run_id = ov.json()["run_id"]
        assert ov.json()["kpis"]["hard_constraint_violations"] == 0

        replay = client.get(f"/api/simulation/{run_id}/replay", headers=headers)
        assert replay.status_code == 200
        assert len(replay.json()["timeline"]) > 0


def test_client_end_to_end_data_entry_analyse_simulate_and_insights():
    with TestClient(app) as client:
        # 1. Register a brand-new client account
        reg = client.post(
            "/api/auth/register",
            json={"email": "plant.director@acme-mfg.test", "full_name": "Acme Plant Lead", "password": "ClientPass!2026"},
        )
        assert reg.status_code in (200, 400)
        if reg.status_code == 200:
            token = reg.json()["access_token"]
        else:
            login = client.post(
                "/api/auth/login",
                json={"email": "client@mx1-factory.local", "password": "MX1Client!2026"},
            )
            assert login.status_code == 200
            token = login.json()["access_token"]

        headers = {"Authorization": f"Bearer {token}"}

        # 2. Load client starter preset and customize orders, machine wear, stock, and quality alert
        cfg = client.get("/api/client/config", headers=headers).json()
        custom_machines = cfg["machines"]
        for m in custom_machines:
            if m["machine_id"] == "M2":
                m["initial_health_score"] = 52.0
                m["initial_tool_wear_min"] = 168.0
        custom_materials = cfg["materials"]
        for mat in custom_materials:
            if mat["material_id"] == "MAT-COIL":
                mat["initial_stock"] = 18.0  # force BOM shortage vs 30 needed

        custom_orders = [
            {
                "order_id": "CUSTOM-901",
                "product_id": "PRD-AX100",
                "quantity": 20,
                "priority": "Urgent",
                "assigned_line": "LINE-A",
                "arrival_time_hr": 0.0,
                "due_time_hr": 8.0,
                "customer": "Acme Robotics",
            },
            {
                "order_id": "CUSTOM-902",
                "product_id": "PRD-AX100",
                "quantity": 15,
                "priority": "High",
                "assigned_line": "LINE-A",
                "arrival_time_hr": 1.0,
                "due_time_hr": 14.0,
                "customer": "Acme Energy",
            },
        ]

        saved = client.put(
            "/api/client/config",
            headers=headers,
            json={
                "company_name": "Acme Precision Plant",
                "defect_hold_threshold_pct": 5.0,
                "initial_quality_alerts": [
                    {"machine_id": "M2", "observed_defect_pct": 7.5, "notes": "Client QA alert"}
                ],
                "machines": custom_machines,
                "materials": custom_materials,
                "products": cfg["products"],
                "orders": custom_orders,
            },
        )
        assert saved.status_code == 200
        assert saved.json()["company_name"] == "Acme Precision Plant"
        assert len(saved.json()["orders"]) == 2

        # 3. Pre-flight AI diagnostics on client data
        analysis = client.post("/api/client/analyse", headers=headers)
        assert analysis.status_code == 200
        a_json = analysis.json()
        assert a_json["summary"]["total_orders"] == 2
        assert a_json["summary"]["material_shortages_detected"] >= 1
        assert a_json["summary"]["conflicts_detected"] >= 1

        # 4. Run Digital Twin simulation (AI vs Baseline) on client's exact inputs
        run_res = client.post(
            "/api/client/run",
            headers=headers,
            json={"seed": 42, "horizon_hours": 24.0, "ai_mode": "ai_multi_agent"},
        )
        assert run_res.status_code == 200
        r_json = run_res.json()
        assert r_json["ai_kpis"]["total_orders"] == 2
        assert r_json["ai_kpis"]["hard_constraint_violations"] == 0
        assert len(r_json["decisions"]) > 0

        # 5. Verify live dashboard endpoints reflect client's custom orders dynamically
        orders_res = client.get("/api/factory/orders", headers=headers).json()
        order_ids = {o["order_id"] for o in orders_res["orders"]}
        assert order_ids == {"CUSTOM-901", "CUSTOM-902"}

        # Restore default full plant preset for clean demo baseline
        restored = client.post("/api/client/preset/full_synthetic_demo", headers=headers)
        assert restored.status_code == 200
        # Re-run default seed 42 so active dashboard matches 24-order baseline
        client.post("/api/simulation/start", headers=headers, json={"seed": 42, "mode": "ai_multi_agent", "horizon_hours": 48.0, "auto_run": True})

