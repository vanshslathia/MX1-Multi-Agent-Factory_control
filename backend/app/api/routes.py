from typing import Literal, Any, Dict, List, Optional
from fastapi import APIRouter, Body, Depends, HTTPException, Query
from sqlalchemy.orm import Session

from app.database.session import get_db
from app.evaluation.archive import list_evaluations, read_episode, read_report
from app.config import PROJECT_ROOT
from app.services import ollama
import json
from app.evaluation.metrics import compute_kpis
from app.models.db_models import (
    AgentProposalRecord,
    CoordinatorDecisionRecord,
    KPIResultRecord,
    MachineConfig,
    ProductionEventRecord,
    SimulationRunRecord,
    User,
)
from app.models.schemas import (
    ClientFactoryBulkUpdate,
    ClientRunRequest,
    DisruptionRequest,
    EvaluationRequest,
    LoginRequest,
    MachineUpdateRequest,
    RegisterRequest,
    SensorReading,
    SimulationStartRequest,
    SimulationStepRequest,
    TokenResponse,
    UserResponse,
)
from app.services.ai4i import classify, machine_check, public_report
from app.services.bulk_import import MAX_BYTES, parse_preview
from app.services.auth_service import create_access_token, get_current_user, hash_password, verify_password
from app.services.client_service import (
    analyse_client_factory,
    apply_client_preset,
    load_factory_config_from_db,
    save_client_bulk_config,
)
from app.services.simulation_manager import SimulationManager, sim_manager
from app.services.workspaces import get_plant, get_plant_db

router = APIRouter(prefix="/api")


@router.get("/health")
def health_check():
    return {"status": "ok", "service": "MX1 Control Tower API", "claude": sim_manager.claude.status()}


# ---------------- Auth ----------------
@router.post("/auth/login", response_model=TokenResponse)
def login(body: LoginRequest, db: Session = Depends(get_db)):
    user = db.query(User).filter(User.email == body.email.strip().lower()).first()
    if not user or not verify_password(body.password, user.password_hash):
        raise HTTPException(status_code=401, detail="Invalid email or password")
    token = create_access_token(user.id, user.email, user.role)
    return TokenResponse(
        access_token=token,
        user=UserResponse(id=user.id, email=user.email, full_name=user.full_name, role=user.role),
    )


@router.post("/auth/register", response_model=TokenResponse)
def register_client(body: RegisterRequest, db: Session = Depends(get_db)):
    email = body.email.strip().lower()
    if db.query(User).filter(User.email == email).first():
        raise HTTPException(status_code=400, detail="An account with this email already exists")
    user = User(
        email=email,
        full_name=body.full_name.strip() or "Client User",
        role="client",
        password_hash=hash_password(body.password),
    )
    db.add(user)
    db.commit()
    db.refresh(user)
    token = create_access_token(user.id, user.email, user.role)
    return TokenResponse(
        access_token=token,
        user=UserResponse(id=user.id, email=user.email, full_name=user.full_name, role=user.role),
    )


@router.post("/auth/logout")
def logout(user: User = Depends(get_current_user)):
    return {"message": f"Logged out {user.email}"}


@router.get("/auth/me", response_model=UserResponse)
def me(user: User = Depends(get_current_user)):
    return UserResponse(id=user.id, email=user.email, full_name=user.full_name, role=user.role)


# ---------------- Factory ----------------
@router.get("/factory/overview")
def factory_overview(plant: SimulationManager = Depends(get_plant)):
    status = plant.get_status()
    eng = plant.engine
    assert eng is not None
    orders = list(eng.factory.orders.values())
    active_orders = sum(1 for o in orders if o.status in ("Queued", "In Progress", "Ready to Dispatch"))
    quality_alerts = sum(1 for o in orders if o.lot_status == "Held")
    shortages = eng.factory.inventory.total_shortage_events()
    return {
        **status,
        "active_orders": active_orders,
        "quality_alerts": quality_alerts,
        "material_shortage_alerts": shortages,
        "telemetry_history": eng.telemetry_history,
        "recent_events": [e.to_dict() for e in eng.events[-15:]][::-1],
    }


@router.get("/factory/machines")
def factory_machines(plant: SimulationManager = Depends(get_plant)):
    plant.ensure_initialized()
    eng = plant.engine
    assert eng is not None
    return {
        "run_id": eng.run_id,
        "sim_time_hr": round(float(eng.env.now), 2),
        "machines": [dict(m.to_dict(), ai4i=machine_check(m)) for m in eng.factory.machines.values()],
        "events": [e.to_dict() for e in eng.events if e.machine_id is not None][-40:][::-1],
    }


@router.put("/factory/machines/{machine_id}")
def update_machine_config(
    machine_id: str,
    body: MachineUpdateRequest,
    db: Session = Depends(get_plant_db),
    plant: SimulationManager = Depends(get_plant),
):
    mc = db.query(MachineConfig).filter(MachineConfig.machine_id == machine_id).first()
    if not mc:
        raise HTTPException(status_code=404, detail=f"Machine {machine_id} not found")
    if body.name is not None:
        mc.name = body.name
    if body.production_line is not None:
        mc.production_line = body.production_line
    if body.production_capacity_units_per_hr is not None:
        mc.production_capacity_units_per_hr = body.production_capacity_units_per_hr
    if body.base_processing_time_min_per_unit is not None:
        mc.base_processing_time_min_per_unit = body.base_processing_time_min_per_unit
    db.commit()

    if plant.engine and machine_id in plant.engine.factory.machines:
        ms = plant.engine.factory.machines[machine_id]
        if body.name is not None:
            ms.name = body.name
        if body.production_capacity_units_per_hr is not None:
            ms.production_capacity_units_per_hr = body.production_capacity_units_per_hr
        if body.base_processing_time_min_per_unit is not None:
            ms.base_processing_time_min_per_unit = body.base_processing_time_min_per_unit
    return {"message": f"Updated {machine_id}", "machine_id": machine_id}


@router.get("/factory/lines")
def factory_lines(plant: SimulationManager = Depends(get_plant)):
    plant.ensure_initialized()
    eng = plant.engine
    assert eng is not None
    return {"lines": [l.to_dict() for l in eng.factory.lines.values()]}


@router.get("/factory/orders")
def factory_orders(plant: SimulationManager = Depends(get_plant)):
    plant.ensure_initialized()
    eng = plant.engine
    assert eng is not None
    orders = [o.to_dict() for o in eng.factory.orders.values()]
    reschedule_events = [e.to_dict() for e in eng.events if e.event_type == "order_rescheduled"][::-1]
    return {"orders": orders, "reschedule_events": reschedule_events, "timeline": eng.timeline,
            "now": float(eng.env.now), "horizon": eng.horizon_hours,
            "lines": [line.to_dict() for line in eng.factory.lines.values()]}


@router.get("/factory/inventory")
def factory_inventory(plant: SimulationManager = Depends(get_plant)):
    plant.ensure_initialized()
    eng = plant.engine
    assert eng is not None
    mats = [m.to_dict() for m in eng.factory.inventory.materials.values()]
    return {
        "materials": mats,
        "suppliers": list(eng.factory.inventory.suppliers.values()),
        "total_procurement_cost": round(eng.factory.inventory.total_procurement_cost, 2),
        "total_holding_cost": round(eng.factory.inventory.total_holding_cost, 2),
        "shortage_events": [e.to_dict() for e in eng.events if e.event_type in ("material_block", "replenishment_ordered", "material_delivered", "disruption") if e.material_id][-30:][::-1],
    }


@router.get("/factory/quality")
def factory_quality(plant: SimulationManager = Depends(get_plant)):
    plant.ensure_initialized()
    eng = plant.engine
    assert eng is not None
    kpis = compute_kpis(eng)
    held_lots = [o.to_dict() for o in eng.factory.orders.values() if o.lot_status == "Held"]
    return {
        "defect_rate_pct": kpis["defect_rate_pct"],
        "total_defective_units": eng.defective_units_total,
        "inspections": eng.quality_inspections[::-1],
        "held_lots": held_lots,
        "quality_alerts": [e.to_dict() for e in eng.events if e.event_type in ("quality_hold", "lot_released")][-30:][::-1],
    }


@router.get("/maintenance/ai4i")
def ai4i_evidence(_: User = Depends(get_current_user)):
    return public_report()


@router.post("/maintenance/ai4i/check")
def check_reading(reading: SensorReading, _: User = Depends(get_current_user)):
    # Read-only sandbox. Never mutate a client factory or advance the clock.
    return classify(reading.model_dump())


@router.get("/factory/maintenance")
def factory_maintenance(plant: SimulationManager = Depends(get_plant)):
    plant.ensure_initialized()
    eng = plant.engine
    assert eng is not None
    machines = [dict(m.to_dict(), ai4i=machine_check(m)) for m in eng.factory.machines.values()]
    recommendations = []
    if plant.coordinator:
        recommendations = [
            p for p in plant.coordinator.proposals_log if p["agent_name"] == "Maintenance Agent"
        ][-15:][::-1]
    return {
        "machines": machines,
        "maintenance_records": eng.maintenance_records[::-1],
        "pending_pm_machines": list(eng.pending_pm_machines),
        "recommendations": recommendations,
        "shifts": eng.factory.shifts,
        "employees": eng.factory.employees,
    }


# ---------------- Agents ----------------
@router.get("/agents")
def get_agents(plant: SimulationManager = Depends(get_plant)):
    plant.ensure_initialized()
    claude_status = plant.claude.status()
    if plant.coordinator:
        agents_list = list(plant.coordinator.latest_agent_status.values())
        decisions = plant.coordinator.decisions_log[-25:][::-1]
    else:
        agents_list = [
            {
                "agent_name": "Rule-Based Controller",
                "responsibility": "Fixed-interval PM, FIFO dispatch, static reorder threshold (Baseline Mode).",
                "status": "Active",
                "reasoning_source": "rule_based_baseline",
                "latest_observation": "AI agents inactive in Rule-Based Baseline mode.",
                "latest_proposal": "Deterministic rule execution",
                "proposal_count": len(plant.rule_controller.decisions_log) if plant.rule_controller else 0,
                "last_updated_hr": round(float(plant.engine.env.now), 2) if plant.engine else 0.0,
            }
        ]
        decisions = (plant.rule_controller.decisions_log[-25:][::-1]) if plant.rule_controller else []

    return {
        "mode": plant.active_mode,
        "model_calls": dict(plant.coordinator.qwen.calls) if plant.coordinator and plant.coordinator.qwen else {},
        "claude_status": claude_status,
        "agents": agents_list,
        "recent_decisions": decisions,
        "conflicts": sorted((d for d in plant.coordinator.decisions_log if d.get("conflict_group")),
                            key=lambda d: -d["timestamp_hr"]) if plant.coordinator else [],
    }


@router.get("/agents/decisions")
def get_agent_decisions(plant: SimulationManager = Depends(get_plant)):
    plant.ensure_initialized()
    if plant.coordinator:
        return {"decisions": plant.coordinator.decisions_log[::-1]}
    if plant.rule_controller:
        return {"decisions": plant.rule_controller.decisions_log[::-1]}
    return {"decisions": []}


@router.get("/agents/activity")
def get_agent_activity(plant: SimulationManager = Depends(get_plant)):
    plant.ensure_initialized()
    if plant.coordinator:
        return {
            "proposals": plant.coordinator.proposals_log[-40:][::-1],
            "decisions": plant.coordinator.decisions_log[-40:][::-1],
        }
    return {"proposals": [], "decisions": []}


# ---------------- Simulation ----------------
@router.get("/simulation/ollama")
def ollama_status(_: User = Depends(get_current_user)):
    return ollama.status()


@router.post("/simulation/start")
def start_simulation(body: SimulationStartRequest, plant: SimulationManager = Depends(get_plant)):
    try:
        return plant.start_new_run(
            seed=body.seed, mode=body.mode, horizon_hours=body.horizon_hours, auto_run=body.auto_run
        )
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc))


@router.post("/simulation/disrupt")
def disrupt_simulation(body: DisruptionRequest, plant: SimulationManager = Depends(get_plant)):
    try:
        return plant.inject(body.run_id, body.kind, body.po_id)
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc))


@router.post("/simulation/step")
def step_simulation(body: SimulationStepRequest, plant: SimulationManager = Depends(get_plant)):
    try:
        return plant.step_run(hours=body.hours, run_id=body.run_id)
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc))


@router.post("/simulation/pause")
def pause_simulation(plant: SimulationManager = Depends(get_plant)):
    return plant.pause()


@router.post("/simulation/resume")
def resume_simulation(plant: SimulationManager = Depends(get_plant)):
    return plant.resume()


@router.post("/simulation/reset")
def reset_simulation(seed: Optional[int] = None, mode: Optional[str] = None, plant: SimulationManager = Depends(get_plant)):
    try:
        return plant.reset(seed=seed, mode=mode)
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc))


@router.get("/simulation/status")
def simulation_status(plant: SimulationManager = Depends(get_plant)):
    return plant.get_status()


@router.post("/simulation/evaluate")
def evaluate_simulations(body: EvaluationRequest, plant: SimulationManager = Depends(get_plant)):
    try:
        return plant.start_evaluation_async(
            num_seeds=body.num_seeds,
            difficulty=body.difficulty,
            start_seed=body.start_seed,
            horizon_hours=body.horizon_hours,
            ai_mode=body.ai_mode,
        )
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc))


@router.get("/simulation/evaluate/status")
def evaluation_progress(plant: SimulationManager = Depends(get_plant)):
    return plant.eval_progress


@router.get("/simulation/benchmarks")
def benchmarks(plant: SimulationManager = Depends(get_plant)):
    return list_evaluations(plant.benchmark_dir)


QWEN_EXAMPLE_DIR = PROJECT_ROOT / "data" / "examples"
QWEN_EXAMPLE_ID = "EVAL-9ccf094c3e914bf78d3e6a9d7d606933"
HOLDOUT_DIR = PROJECT_ROOT / "data" / "validation"
HOLDOUT_ID = "EVAL-3e9719971f794671ab3e7d7615d82666"


@router.get("/simulation/ollama/example")
def ollama_example(_: User = Depends(get_current_user)):
    """The recorded synthetic demo is separate from both practice and the frozen test."""
    try:
        report = read_report(QWEN_EXAMPLE_ID, QWEN_EXAMPLE_DIR)
    except FileNotFoundError:
        raise HTTPException(404, "Qwen example archive missing")
    return {key: report[key] for key in ("evaluation_id", "start_seed", "num_seeds",
                                        "ai_mode", "horizon_hours", "completed_at")}


@router.get("/simulation/holdout")
def held_out_results(_: User = Depends(get_current_user)):
    """Read-only synthetic evidence, separate from all user workspaces."""
    try:
        return read_report(HOLDOUT_ID, HOLDOUT_DIR)
    except FileNotFoundError:
        raise HTTPException(404, "Bundled validation archive missing")


@router.get("/simulation/results")
def evaluation_results(evaluation_id: Optional[str] = None, plant: SimulationManager = Depends(get_plant)):
    if evaluation_id is None:
        saved = list_evaluations(plant.benchmark_dir)
        if not saved:
            if plant.workspace is not None:
                return None
            # A read must never launch an experiment or overwrite running progress.
            return json.loads((PROJECT_ROOT / "docs" / "benchmark.json").read_text(encoding="utf8"))
        evaluation_id = saved[0]["evaluation_id"]
    try:
        return read_report(evaluation_id, plant.benchmark_dir)
    except (FileNotFoundError, KeyError):
        raise HTTPException(status_code=404, detail="Benchmark not found")


# ---------------- Decision History & Replay ----------------
@router.get("/decisions")
def list_decisions(
    run_id: Optional[str] = Query(default=None),
    agent_name: Optional[str] = Query(default=None),
    decision_status: Optional[str] = Query(default=None),
    db: Session = Depends(get_plant_db),
    plant: SimulationManager = Depends(get_plant),
):
    plant.ensure_initialized()
    q = db.query(CoordinatorDecisionRecord)
    if run_id:
        q = q.filter(CoordinatorDecisionRecord.run_id == run_id)
    if agent_name:
        q = q.filter(CoordinatorDecisionRecord.agent_name == agent_name)
    if decision_status:
        q = q.filter(CoordinatorDecisionRecord.decision_status == decision_status)
    rows = q.order_by(CoordinatorDecisionRecord.id.desc()).limit(300).all()

    runs = db.query(SimulationRunRecord).order_by(SimulationRunRecord.created_at.desc()).limit(30).all()
    return {
        "runs": [
            {
                "run_id": r.run_id,
                "seed": r.seed,
                "mode": r.mode,
                "reasoning_source": r.reasoning_source,
                "status": r.status,
                "current_sim_time_hr": r.current_sim_time_hr,
            }
            for r in runs
        ],
        "decisions": [
            {
                "id": r.id,
                "run_id": r.run_id,
                "proposal_id": r.proposal_id,
                "mode": r.mode,
                "timestamp_hr": r.timestamp_hr,
                "agent_name": r.agent_name,
                "proposed_action": r.proposed_action,
                "action_params": r.action_params,
                "decision_status": r.decision_status,
                "coordinator_reason": r.coordinator_reason,
                "validation_passed": r.validation_passed,
                "validation_message": r.validation_message,
                "actual_outcome": r.actual_outcome,
                "conflict_group": r.conflict_group,
                "reasoning_source": r.reasoning_source,
            }
            for r in rows
        ],
    }


@router.get("/decisions/{decision_id}")
def get_decision_detail(
    decision_id: int,
    db: Session = Depends(get_plant_db),
    plant: SimulationManager = Depends(get_plant),
):
    rec = db.query(CoordinatorDecisionRecord).filter(CoordinatorDecisionRecord.id == decision_id).first()
    if not rec:
        raise HTTPException(status_code=404, detail="Decision not found")
    prop = (
        db.query(AgentProposalRecord).filter(AgentProposalRecord.id == rec.proposal_id).first()
        if rec.proposal_id
        else None
    )
    return {
        "decision": {
            "id": rec.id,
            "run_id": rec.run_id,
            "mode": rec.mode,
            "timestamp_hr": rec.timestamp_hr,
            "agent_name": rec.agent_name,
            "proposed_action": rec.proposed_action,
            "action_params": rec.action_params,
            "decision_status": rec.decision_status,
            "coordinator_reason": rec.coordinator_reason,
            "validation_passed": rec.validation_passed,
            "validation_message": rec.validation_message,
            "actual_outcome": rec.actual_outcome,
            "conflict_group": rec.conflict_group,
            "reasoning_source": rec.reasoning_source,
        },
        "proposal": {
            "observation": prop.observation,
            "reason": prop.reason,
            "expected_impact": prop.expected_impact,
            "urgency_score": prop.urgency_score,
            "factory_state_summary": prop.factory_state_summary,
        }
        if prop
        else None,
    }


@router.get("/simulation/{run_id}/replay")
def replay_simulation_run(
    run_id: str,
    db: Session = Depends(get_plant_db),
    plant: SimulationManager = Depends(get_plant),
):
    if run_id.startswith("EVAL-"):
        try:
            directory = plant.benchmark_dir
            if run_id.startswith(HOLDOUT_ID + "-"):
                directory = HOLDOUT_DIR
            elif run_id.startswith(QWEN_EXAMPLE_ID + "-"):
                directory = QWEN_EXAMPLE_DIR
            return read_episode(run_id, directory)
        except (FileNotFoundError, KeyError):
            raise HTTPException(status_code=404, detail="Benchmark episode not found")
    run = db.query(SimulationRunRecord).filter(SimulationRunRecord.run_id == run_id).first()
    if not run:
        raise HTTPException(status_code=404, detail=f"Simulation run {run_id} not found")
    kpi = db.query(KPIResultRecord).filter(KPIResultRecord.run_id == run_id).first()
    proposals = (
        db.query(AgentProposalRecord)
        .filter(AgentProposalRecord.run_id == run_id)
        .order_by(AgentProposalRecord.timestamp_hr.asc(), AgentProposalRecord.id.asc())
        .all()
    )
    prop_map = {p.id: p for p in proposals}
    decisions = (
        db.query(CoordinatorDecisionRecord)
        .filter(CoordinatorDecisionRecord.run_id == run_id)
        .order_by(CoordinatorDecisionRecord.timestamp_hr.asc(), CoordinatorDecisionRecord.id.asc())
        .all()
    )
    events = (
        db.query(ProductionEventRecord)
        .filter(ProductionEventRecord.run_id == run_id)
        .order_by(ProductionEventRecord.timestamp_hr.asc(), ProductionEventRecord.id.asc())
        .all()
    )

    timeline = []
    for d in decisions:
        p = prop_map.get(d.proposal_id)
        timeline.append(
            {
                "decision_id": d.id,
                "timestamp_hr": d.timestamp_hr,
                "agent_name": d.agent_name,
                "reasoning_source": d.reasoning_source,
                "observation": p.observation if p else "",
                "proposed_action": d.proposed_action,
                "action_params": d.action_params,
                "agent_reason": p.reason if p else "",
                "expected_impact": p.expected_impact if p else "",
                "decision_status": d.decision_status,
                "coordinator_reason": d.coordinator_reason,
                "validation_passed": d.validation_passed,
                "validation_message": d.validation_message,
                "actual_outcome": d.actual_outcome,
                "conflict_group": d.conflict_group,
                "factory_state_summary": p.factory_state_summary if p else {},
                "tradeoff": p.factory_state_summary.get("tradeoff") if p else None,
            }
        )

    return {
        "run": {
            "run_id": run.run_id,
            "seed": run.seed,
            "mode": run.mode,
            "reasoning_source": run.reasoning_source,
            "status": run.status,
            "horizon_hours": run.horizon_hours,
            "current_sim_time_hr": run.current_sim_time_hr,
        },
        "kpis": {
            "otif_pct": kpi.otif_pct,
            "total_operational_cost": kpi.total_operational_cost,
            "cost_breakdown": kpi.cost_breakdown,
            "hard_constraint_violations": kpi.hard_constraint_violations,
        }
        if kpi
        else None,
        "timeline": timeline,
        "events": [
            {
                "timestamp_hr": e.timestamp_hr,
                "event_type": e.event_type,
                "severity": e.severity,
                "machine_id": e.machine_id,
                "order_id": e.order_id,
                "message": e.message,
            }
            for e in events
        ],
    }


# ---------------- Client Factory Data Entry & Guided AI Journey ----------------
@router.post("/client/import/{kind}")
def preview_client_file(kind: Literal["orders", "inventory"], extension: Literal["csv", "xlsx"],
                        data: bytes = Body(media_type="application/octet-stream"),
                        db: Session = Depends(get_plant_db), plant: SimulationManager = Depends(get_plant)):
    if len(data) > MAX_BYTES:
        raise HTTPException(status_code=413, detail="File exceeds 2 MB.")
    config = load_factory_config_from_db(db)
    try:
        return {"rows": parse_preview(data, extension, kind, config)}
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc
    except Exception as exc:
        # Malformed OOXML can surface exceptions from multiple parser backends.
        raise HTTPException(status_code=400, detail="Cannot parse file. Check the template and format.") from exc


@router.get("/client/config")
def get_client_config(db: Session = Depends(get_plant_db), plant: SimulationManager = Depends(get_plant)):
    return {**load_factory_config_from_db(db), "shared_demo": plant.workspace is None}


@router.put("/client/config")
def update_client_config(
    body: ClientFactoryBulkUpdate,
    db: Session = Depends(get_plant_db),
    plant: SimulationManager = Depends(get_plant),
):
    try:
        with plant.lock:
            result = save_client_bulk_config(db, body)
            plant.refresh_preview()
            return result
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc))


@router.post("/client/preset/{preset_name}")
def load_client_preset(
    preset_name: str,
    db: Session = Depends(get_plant_db),
    plant: SimulationManager = Depends(get_plant),
):
    try:
        with plant.lock:
            result = apply_client_preset(db, preset_name)
            plant.refresh_preview()
            return result
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc))


@router.post("/client/analyse")
def run_client_preflight_analysis(
    db: Session = Depends(get_plant_db),
    plant: SimulationManager = Depends(get_plant),
):
    return analyse_client_factory(db)


@router.post("/client/run")
def run_client_digital_twin(
    body: ClientRunRequest,
    plant: SimulationManager = Depends(get_plant),
):
    try:
        return plant.run_client_comparison(
            seed=body.seed,
            horizon_hours=body.horizon_hours,
            ai_mode=body.ai_mode,
        )
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc))

