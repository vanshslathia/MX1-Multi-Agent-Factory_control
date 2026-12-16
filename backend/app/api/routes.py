from typing import Literal, Any, Dict, List, Optional
from fastapi import APIRouter, Body, Depends, HTTPException, Query
from sqlalchemy.orm import Session

from app.database.session import get_db
from app.evaluation.archive import list_evaluations, read_episode, read_report
from app.config import PROJECT_ROOT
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
    SimulationStartRequest,
    SimulationStepRequest,
    TokenResponse,
    UserResponse,
)
from app.services.bulk_import import MAX_BYTES, parse_preview
from app.services.auth_service import create_access_token, get_current_user, hash_password, verify_password
from app.services.client_service import (
    analyse_client_factory,
    apply_client_preset,
    load_factory_config_from_db,
    save_client_bulk_config,
)
from app.services.simulation_manager import sim_manager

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
def factory_overview(_: User = Depends(get_current_user)):
    status = sim_manager.get_status()
    eng = sim_manager.engine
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
def factory_machines(_: User = Depends(get_current_user)):
    sim_manager.ensure_initialized()
    eng = sim_manager.engine
    assert eng is not None
    return {
        "run_id": eng.run_id,
        "sim_time_hr": round(float(eng.env.now), 2),
        "machines": [m.to_dict() for m in eng.factory.machines.values()],
        "events": [e.to_dict() for e in eng.events if e.machine_id is not None][-40:][::-1],
    }


@router.put("/factory/machines/{machine_id}")
def update_machine_config(
    machine_id: str,
    body: MachineUpdateRequest,
    db: Session = Depends(get_db),
    _: User = Depends(get_current_user),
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

    if sim_manager.engine and machine_id in sim_manager.engine.factory.machines:
        ms = sim_manager.engine.factory.machines[machine_id]
        if body.name is not None:
            ms.name = body.name
        if body.production_capacity_units_per_hr is not None:
            ms.production_capacity_units_per_hr = body.production_capacity_units_per_hr
        if body.base_processing_time_min_per_unit is not None:
            ms.base_processing_time_min_per_unit = body.base_processing_time_min_per_unit
    return {"message": f"Updated {machine_id}", "machine_id": machine_id}


@router.get("/factory/lines")
def factory_lines(_: User = Depends(get_current_user)):
    sim_manager.ensure_initialized()
    eng = sim_manager.engine
    assert eng is not None
    return {"lines": [l.to_dict() for l in eng.factory.lines.values()]}


@router.get("/factory/orders")
def factory_orders(_: User = Depends(get_current_user)):
    sim_manager.ensure_initialized()
    eng = sim_manager.engine
    assert eng is not None
    orders = [o.to_dict() for o in eng.factory.orders.values()]
    reschedule_events = [e.to_dict() for e in eng.events if e.event_type == "order_rescheduled"][::-1]
    return {"orders": orders, "reschedule_events": reschedule_events, "timeline": eng.timeline,
            "now": float(eng.env.now), "horizon": eng.horizon_hours,
            "lines": [line.to_dict() for line in eng.factory.lines.values()]}


@router.get("/factory/inventory")
def factory_inventory(_: User = Depends(get_current_user)):
    sim_manager.ensure_initialized()
    eng = sim_manager.engine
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
def factory_quality(_: User = Depends(get_current_user)):
    sim_manager.ensure_initialized()
    eng = sim_manager.engine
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


@router.get("/factory/maintenance")
def factory_maintenance(_: User = Depends(get_current_user)):
    sim_manager.ensure_initialized()
    eng = sim_manager.engine
    assert eng is not None
    machines = [m.to_dict() for m in eng.factory.machines.values()]
    recommendations = []
    if sim_manager.coordinator:
        recommendations = [
            p for p in sim_manager.coordinator.proposals_log if p["agent_name"] == "Maintenance Agent"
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
def get_agents(_: User = Depends(get_current_user)):
    sim_manager.ensure_initialized()
    claude_status = sim_manager.claude.status()
    if sim_manager.coordinator:
        agents_list = list(sim_manager.coordinator.latest_agent_status.values())
        decisions = sim_manager.coordinator.decisions_log[-25:][::-1]
    else:
        agents_list = [
            {
                "agent_name": "Rule-Based Controller",
                "responsibility": "Fixed-interval PM, FIFO dispatch, static reorder threshold (Baseline Mode).",
                "status": "Active",
                "reasoning_source": "rule_based_baseline",
                "latest_observation": "AI agents inactive in Rule-Based Baseline mode.",
                "latest_proposal": "Deterministic rule execution",
                "proposal_count": len(sim_manager.rule_controller.decisions_log) if sim_manager.rule_controller else 0,
                "last_updated_hr": round(float(sim_manager.engine.env.now), 2) if sim_manager.engine else 0.0,
            }
        ]
        decisions = (sim_manager.rule_controller.decisions_log[-25:][::-1]) if sim_manager.rule_controller else []

    return {
        "mode": sim_manager.active_mode,
        "claude_status": claude_status,
        "agents": agents_list,
        "recent_decisions": decisions,
        "conflicts": sorted((d for d in sim_manager.coordinator.decisions_log if d.get("conflict_group")),
                            key=lambda d: -d["timestamp_hr"]) if sim_manager.coordinator else [],
    }


@router.get("/agents/decisions")
def get_agent_decisions(_: User = Depends(get_current_user)):
    sim_manager.ensure_initialized()
    if sim_manager.coordinator:
        return {"decisions": sim_manager.coordinator.decisions_log[::-1]}
    if sim_manager.rule_controller:
        return {"decisions": sim_manager.rule_controller.decisions_log[::-1]}
    return {"decisions": []}


@router.get("/agents/activity")
def get_agent_activity(_: User = Depends(get_current_user)):
    sim_manager.ensure_initialized()
    if sim_manager.coordinator:
        return {
            "proposals": sim_manager.coordinator.proposals_log[-40:][::-1],
            "decisions": sim_manager.coordinator.decisions_log[-40:][::-1],
        }
    return {"proposals": [], "decisions": []}


# ---------------- Simulation ----------------
@router.post("/simulation/start")
def start_simulation(body: SimulationStartRequest, _: User = Depends(get_current_user)):
    try:
        return sim_manager.start_new_run(
            seed=body.seed, mode=body.mode, horizon_hours=body.horizon_hours, auto_run=body.auto_run
        )
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc))


@router.post("/simulation/disrupt")
def disrupt_simulation(body: DisruptionRequest, _: User = Depends(get_current_user)):
    try:
        return sim_manager.inject(body.run_id, body.kind, body.po_id)
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc))


@router.post("/simulation/step")
def step_simulation(body: SimulationStepRequest, _: User = Depends(get_current_user)):
    try:
        return sim_manager.step_run(hours=body.hours, run_id=body.run_id)
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc))


@router.post("/simulation/pause")
def pause_simulation(_: User = Depends(get_current_user)):
    return sim_manager.pause()


@router.post("/simulation/resume")
def resume_simulation(_: User = Depends(get_current_user)):
    return sim_manager.resume()


@router.post("/simulation/reset")
def reset_simulation(seed: Optional[int] = None, mode: Optional[str] = None, _: User = Depends(get_current_user)):
    try:
        return sim_manager.reset(seed=seed, mode=mode)
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc))


@router.get("/simulation/status")
def simulation_status(_: User = Depends(get_current_user)):
    return sim_manager.get_status()


@router.post("/simulation/evaluate")
def evaluate_simulations(body: EvaluationRequest, _: User = Depends(get_current_user)):
    try:
        return sim_manager.start_evaluation_async(
            num_seeds=body.num_seeds,
            start_seed=body.start_seed,
            horizon_hours=body.horizon_hours,
            ai_mode=body.ai_mode,
        )
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc))


@router.get("/simulation/evaluate/status")
def evaluation_progress(_: User = Depends(get_current_user)):
    return sim_manager.eval_progress


@router.get("/simulation/benchmarks")
def benchmarks(_: User = Depends(get_current_user)):
    return list_evaluations()


@router.get("/simulation/results")
def evaluation_results(evaluation_id: Optional[str] = None, _: User = Depends(get_current_user)):
    if evaluation_id is None:
        saved = list_evaluations()
        if not saved:
            # A read must never launch an experiment or overwrite running progress.
            return json.loads((PROJECT_ROOT / "docs" / "benchmark.json").read_text(encoding="utf8"))
        evaluation_id = saved[0]["evaluation_id"]
    try:
        return read_report(evaluation_id)
    except (FileNotFoundError, KeyError):
        raise HTTPException(status_code=404, detail="Benchmark not found")


# ---------------- Decision History & Replay ----------------
@router.get("/decisions")
def list_decisions(
    run_id: Optional[str] = Query(default=None),
    agent_name: Optional[str] = Query(default=None),
    decision_status: Optional[str] = Query(default=None),
    db: Session = Depends(get_db),
    _: User = Depends(get_current_user),
):
    sim_manager.ensure_initialized()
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
    db: Session = Depends(get_db),
    _: User = Depends(get_current_user),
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
    db: Session = Depends(get_db),
    _: User = Depends(get_current_user),
):
    if run_id.startswith("EVAL-"):
        try:
            return read_episode(run_id)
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
                        db: Session = Depends(get_db), _: User = Depends(get_current_user)):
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
def get_client_config(db: Session = Depends(get_db), _: User = Depends(get_current_user)):
    return load_factory_config_from_db(db)


@router.put("/client/config")
def update_client_config(
    body: ClientFactoryBulkUpdate,
    db: Session = Depends(get_db),
    _: User = Depends(get_current_user),
):
    try:
        return save_client_bulk_config(db, body)
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc))


@router.post("/client/preset/{preset_name}")
def load_client_preset(
    preset_name: str,
    db: Session = Depends(get_db),
    _: User = Depends(get_current_user),
):
    try:
        return apply_client_preset(db, preset_name)
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc))


@router.post("/client/analyse")
def run_client_preflight_analysis(
    db: Session = Depends(get_db),
    _: User = Depends(get_current_user),
):
    return analyse_client_factory(db)


@router.post("/client/run")
def run_client_digital_twin(
    body: ClientRunRequest,
    _: User = Depends(get_current_user),
):
    try:
        return sim_manager.run_client_comparison(
            seed=body.seed,
            horizon_hours=body.horizon_hours,
            ai_mode=body.ai_mode,
        )
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc))

