from pathlib import Path

import pytest
from fastapi.testclient import TestClient

from app.agents.claude_adapter import ClaudeAdapter
from app.agents.coordinator_agent import CoordinatorAgent
from app.evaluation.ai_runner import run_ai_episode
from app.evaluation.baseline import run_rule_based_episode
from app.evaluation.metrics import compute_kpis
from app.main import app
from app.services.simulation_manager import sim_manager
from app.simulator.simulation_engine import SimulationEngine

EXAMPLES = Path(__file__).resolve().parents[2] / "docs" / "examples"


@pytest.fixture
def client():
    with TestClient(app) as c:
        result = c.post("/api/auth/login", json={"email": "operator@mx1-factory.local", "password": "MX1Control!2026"})
        c.headers["Authorization"] = "Bearer " + result.json()["access_token"]
        assert c.post("/api/client/preset/full_synthetic_demo").is_success
        yield c


def test_m2_live_conflict_service_and_persistent_explanation(client):
    run = client.post("/api/simulation/reset?seed=42&mode=ai_multi_agent").json()
    assert run["sim_time_hr"] == 1 and run["m2_job"] == "ORD-1001"
    assert run["kpis"]["cost_breakdown"]["late_delivery_penalty"] == 0
    body = {"run_id": run["run_id"], "kind": "m2_spike"}
    res = client.post("/api/simulation/disrupt", json=body).json()
    assert res["sim_time_hr"] == 1 and res["m2_job"] is None
    assert client.post("/api/simulation/disrupt", json=body).status_code == 400
    conflicts = client.get("/api/agents").json()["conflicts"]
    assert conflicts[0]["conflict_group"].startswith("CONFLICT-M2-ORD-1001-T1")
    assert conflicts[0]["tradeoff"]["winner"] == "a"
    assert conflicts[0]["tradeoff"]["a"]["total"] == 1354.75
    assert conflicts[0]["tradeoff"]["b"]["total"] == 1787.75
    assert conflicts[1]["tradeoff"]["winner"] == "b"
    assert client.post("/api/simulation/step", json={"hours": 3}).is_success
    blocks = [b for b in client.get("/api/factory/orders").json()["timeline"] if b["machine_id"] == "M2"]
    assert [b["kind"] for b in blocks] == ["production", "pm", "production"]
    assert blocks[0]["end"] == blocks[1]["start"]
    assert blocks[1]["end"] == blocks[2]["start"]
    assert blocks[0]["order_id"] == blocks[2]["order_id"]
    client.post("/api/simulation/reset")
    replay = client.get("/api/simulation/" + run["run_id"] + "/replay").json()
    assert conflicts[0]["tradeoff"] in [d["tradeoff"] for d in replay["timeline"]]
    assert any(e["event_type"] == "disruption" and e["timestamp_hr"] == 1 for e in replay["events"])


def test_real_supplier_delay_and_rush_order(client):
    before = client.post("/api/simulation/reset?seed=42&mode=ai_multi_agent").json()
    run = before["run_id"]
    po = before["open_pos"][0]
    body = {"run_id": run, "kind": "po_delay", "po_id": po["po_id"]}
    assert client.post("/api/simulation/disrupt", json=body).is_success
    assert client.post("/api/simulation/disrupt", json=body).is_success
    for _ in range(2):
        assert client.post("/api/simulation/disrupt", json={"run_id": run, "kind": "rush_order"}).is_success
    orders = client.get("/api/factory/orders").json()["orders"]
    rush = [o for o in orders if o["order_id"].startswith("RUSH-")]
    assert len(orders) == 26 and len(rush) == 2
    assert all(o["arrival_time_hr"] == 1 and o["due_time_hr"] == 5 and o["priority"] == "Urgent" for o in rush)
    client.post("/api/simulation/step", json={"hours": po["eta"] + 10})
    assert po["po_id"] in [p.po_id for p in sim_manager.engine.open_pos()]
    client.post("/api/simulation/step", json={"hours": 2})
    deliveries = [e for e in sim_manager.engine.events if e.event_type == "material_delivered" and po["po_id"] in e.message]
    assert len(deliveries) == 1
    assert round(deliveries[0].timestamp_hr, 2) == po["eta"] + 12
    assert client.post("/api/simulation/disrupt", json=body).status_code == 400
    assert len(client.get("/api/client/config").json()["orders"]) == 24


def test_disruption_guards_and_interactive_controls(client):
    run = client.post("/api/simulation/start", json={"auto_run": False, "horizon_hours": 8}).json()
    body = {"run_id": run["run_id"], "kind": "rush_order"}
    url = "/api/simulation/disrupt"
    assert client.post(url, json={**body, "kind": "no"}).status_code == 422
    assert client.post(url, json={**body, "run_id": "old"}).status_code == 400
    assert client.post("/api/simulation/step", json={"run_id": "old"}).status_code == 400
    assert client.post("/api/simulation/pause").json()["paused"]
    assert client.post(url, json=body).status_code == 400
    assert client.post("/api/simulation/step", json={}).status_code == 400
    assert not client.post("/api/simulation/resume").json()["paused"]
    assert client.post("/api/simulation/step", json={"hours": 24}).json()["sim_time_hr"] == 8
    assert client.post(url, json=body).status_code == 400
    assert client.post("/api/simulation/reset?mode=claude_live").status_code == 400
    assert client.post("/api/simulation/reset?seed=-1").status_code == 400
    assert client.post("/api/simulation/reset?mode=unknown").status_code == 400
    client.headers.pop("Authorization")
    assert client.post(url, json=body).status_code == 401


@pytest.mark.parametrize("kind", ["orders", "inventory"])
@pytest.mark.parametrize("ext", ["csv", "xlsx"])
def test_import_preview_only_and_save(client, kind, ext):
    old = client.get("/api/client/config").json()
    res = client.post(f"/api/client/import/{kind}?extension={ext}", content=(EXAMPLES / f"{kind}.{ext}").read_bytes(),
                      headers={"Content-Type": "application/octet-stream"})
    assert res.is_success, res.text
    assert client.get("/api/client/config").json() == old
    rows = res.json()["rows"]
    if kind == "orders":
        assert rows[0]["customer"] == "Apex, Robotics" and len(rows) == 3
        old["orders"] = rows
    else:
        assert rows == [{"material_id": "MAT-COIL", "initial_stock": 10}]
        next(m for m in old["materials"] if m["material_id"] == "MAT-COIL").update(rows[0])
    saved = client.put("/api/client/config", json=old)
    assert saved.is_success
    assert client.post("/api/client/analyse").json()["summary"]["total_orders"] == len(old["orders"])


def test_malformed_imports_fail_atomically(client):
    old = client.get("/api/client/config").json()
    header, first = (EXAMPLES / "orders.csv").read_bytes().splitlines()[:2]
    for kind, ext, content in [
        ("orders", "csv", b"missing,headers"),
        ("orders", "xlsx", b"invalid workbook"),
        ("orders", "csv", b"\n".join([header, first, first])),
        ("orders", "csv", header + b"\n" + first.replace(b"AX100", b"OTHER")),
        ("orders", "csv", header + b"\n" + first.replace(b",20,", b",-2,")),
        ("orders", "csv", header + b"\n" + first.replace(b",0,8,", b",9,8,")),
        ("inventory", "csv", b"material_id,initial_stock\nMAT-COIL,3\nBAD,-1"),
        ("inventory", "csv", b"material_id,initial_stock\nMAT-COIL,NaN"),
    ]:
        r = client.post(f"/api/client/import/{kind}?extension={ext}", content=content,
                        headers={"Content-Type": "application/octet-stream"})
        assert r.status_code == 400, r.text
    assert client.get("/api/client/config").json() == old


@pytest.mark.parametrize("runner", [run_ai_episode, run_rule_based_episode])
def test_timeline_nonoverlap_and_rework(runner):
    result = runner(seed=42, horizon_hours=48)
    engine = result["engine"]
    assert any(b["kind"] == "breakdown" for b in engine.timeline)
    for mid in engine.factory.machines:
        blocks = [b for b in engine.timeline if b["machine_id"] == mid]
        assert all(b["start"] < (b["end"] or 48) for b in blocks)
        assert all(a["end"] <= b["start"] for a, b in zip(blocks, blocks[1:]))
    assert {b["order_id"] for b in engine.timeline if b["order_id"]} == {
        o.order_id for o in engine.factory.orders.values() if o.started_at_hr is not None}
    assert all(o.good_qty == o.quantity for o in engine.factory.orders.values()
               if o.status in ("Ready to Dispatch", "Dispatched"))
    assert result["kpis"]["defect_rate_pct"] == round(100 * engine.defective_units_total /
                                                       sum(q["inspected_qty"] for q in engine.quality_inspections), 2)
    for d in result["decisions"]:
        if d.get("conflict_group"):
            for k in ("a", "b"):
                option = d["tradeoff"][k]
                assert option["total"] == round(sum(option["costs"].values()), 2)
    assert result["kpis"]["hard_constraint_violations"] == 0


def test_shield_detects_real_breaches_only():
    eng = SimulationEngine("audit", 42)
    assert not eng.validate_and_execute_action("Materials Agent", "dispatch_order", {})[0]
    assert compute_kpis(eng)["hard_constraint_violations"] == 0
    eng.factory.inventory.materials["MAT-COIL"].on_hand = -1
    eng.factory.orders["ORD-1001"].status = "Dispatched"
    assert compute_kpis(eng)["hard_constraint_violations"] == 2
    assert compute_kpis(eng)["hard_constraint_violations"] == 2


def test_material_and_maintenance_defer_options():
    eng = SimulationEngine("cost", 42)
    m2 = eng.factory.machines["M2"]
    m2.current_job = "ORD-1001"
    m2.failure_probability = 0.01
    coord = CoordinatorAgent(ClaudeAdapter())
    proposals = [
        {"proposed_action": "schedule_maintenance", "action_params": {"machine_id": "M2"}},
        {"proposed_action": "request_replenishment",
         "action_params": {"material_id": "MAT-COIL", "quantity": 5, "expedited": True}},
    ]
    decisions = coord._resolve_conflicts_policy(eng, proposals, 1)
    assert all(d["tradeoff"]["winner"] == "b" for d in decisions)
    assert decisions[1]["tradeoff"]["a"]["costs"]["surcharge"] > 0

