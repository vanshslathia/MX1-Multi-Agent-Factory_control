import threading
from contextlib import contextmanager
from app.services.ollama import MODE, OllamaError, Qwen, reasoning_source
import uuid
from pathlib import Path
from datetime import datetime, timezone
from typing import Any, Dict, List, Optional
from sqlalchemy.orm import Session

from app.agents.claude_adapter import ClaudeAdapter
from app.agents.coordinator_agent import CoordinatorAgent
from app.database.session import SessionLocal
from app.evaluation.baseline import RuleBasedController
from app.evaluation.archive import archive_evaluation
from app.evaluation.metrics import compute_kpis
from app.models.db_models import (
    AgentProposalRecord,
    CoordinatorDecisionRecord,
    KPIResultRecord,
    MachineConfig,
    MaintenanceRecord,
    ProductionEventRecord,
    QualityInspectionRecord,
    SimulationRunRecord,
)
from app.services.client_service import load_factory_config_from_db
from app.simulator.simulation_engine import SimulationEngine


class SimulationManager:
    """
    Manages the active interactive digital twin session, persistence to SQLite,
    and background 50-seed paired evaluation runs.
    """

    def __init__(self, sessions=SessionLocal, *, workspace: Path | None = None):
        self.sessions = sessions
        self.workspace = workspace
        self.benchmark_dir = workspace / "benchmarks" if workspace else None
        self.lock = threading.RLock()
        self.claude = ClaudeAdapter()
        self.engine: Optional[SimulationEngine] = None
        self.coordinator: Optional[CoordinatorAgent] = None
        self.rule_controller: Optional[RuleBasedController] = None
        self.paused: bool = False
        self.running: bool = False
        self.active_run_id: str = ""
        self.preview = False
        self.active_mode: str = "ai_multi_agent"
        self.active_seed: int = 42
        self.provider_error: str | None = None

        self.latest_evaluation: Optional[Dict[str, Any]] = None
        self.eval_progress: Dict[str, Any] = {
            "status": "idle",
            "completed": 0,
            "total": 0,
            "error": None,
        }

    def _load_machine_overrides(self, db: Session) -> Dict[str, Dict[str, Any]]:
        rows = db.query(MachineConfig).all()
        return {
            r.machine_id: {
                "name": r.name,
                "production_line": r.production_line,
                "production_capacity_units_per_hr": r.production_capacity_units_per_hr,
                "base_processing_time_min_per_unit": r.base_processing_time_min_per_unit,
            }
            for r in rows
        }

    def ensure_initialized(self) -> None:
        with self.lock:
            if self.engine is None:
                self.start_new_run(preview=self.workspace is not None)

    def start_new_run(
        self,
        seed: int = 42,
        mode: str = "ai_multi_agent",
        horizon_hours: float = 48.0,
        auto_run: bool = True,
        *, preview: bool = False,
    ) -> Dict[str, Any]:
        with self.lock:
            if mode == "claude_live" and not self.claude.is_available():
                raise ValueError(self.claude.status()["blocker"])

            run_id = f"RUN-{mode.upper()[:2]}-S{seed}-{uuid.uuid4().hex[:6]}"
            source = reasoning_source(mode)
            qwen = Qwen() if mode == MODE else None

            db = self.sessions()
            try:
                overrides = self._load_machine_overrides(db)
                factory_cfg = load_factory_config_from_db(db)
            finally:
                db.close()

            coordinator = None
            rules = None
            if mode == "rule_based":
                rules = RuleBasedController()
                cb = rules.tick
            else:
                coordinator = CoordinatorAgent(self.claude, qwen=qwen)

                def cb(eng):
                    coordinator.tick(eng, use_claude_api=mode == "claude_live")

            engine = SimulationEngine(
                run_id=run_id, seed=seed, mode=mode, horizon_hours=horizon_hours,
                machine_overrides=overrides, controller_callback=cb, factory_config=factory_cfg,
            )

            # Stage the new run until every initial vote validates. A missing model,
            # failed inference or invalid response must not replace the active plant.
            if not preview:
                self.running = True
                try:
                    if auto_run:
                        engine.run_all()
                        if coordinator:
                            cb(engine)
                    else:
                        engine.step(1.0)
                finally:
                    self.running = False

            self.active_run_id = run_id
            self.active_mode = mode
            self.active_seed = seed
            self.paused = False
            self.preview = preview
            self.provider_error = None
            self.engine = engine
            self.coordinator = coordinator
            self.rule_controller = rules
            if not preview:
                self._create_run_record(run_id, seed, mode, source, horizon_hours)
                self._persist_run_snapshot(completed=auto_run)
            return self._status_snapshot()

    @contextmanager
    def _inference_guard(self):
        try:
            yield
        except OllamaError as exc:
            # SimPy may already have progressed to the next decision boundary.
            # Never skip a failed tick or retry a disruption on that partial state.
            self.provider_error = f"{exc} Run stopped. Reset Interactive to start again."
            self.paused = True
            self._persist_run_snapshot(completed=False)
            raise OllamaError(self.provider_error) from exc

    def refresh_preview(self):
        with self.lock:
            if self.preview:
                self.start_new_run(preview=True)

    def _require_run(self):
        if self.provider_error:
            raise ValueError(self.provider_error)
        if self.preview:
            raise ValueError("Start a simulation in Simulation Lab or run a client comparison first.")

    def inject(self, run_id: str, kind: str, po_id: Optional[str]):
        with self.lock:
            self._require_run()
            if not self.engine or run_id != self.active_run_id:
                raise ValueError("The active run changed. Refresh before injecting.")
            if self.paused:
                raise ValueError("Resume before injecting.")
            with self._inference_guard():
                self.engine.inject(kind, po_id)
            self._persist_run_snapshot(completed=False)
            return self.get_status()

    def step_run(self, hours: float = 1.0, run_id: Optional[str] = None) -> Dict[str, Any]:
        with self.lock:
            self.ensure_initialized()
            assert self.engine is not None
            self._require_run()
            if self.paused:
                raise ValueError("Simulation is paused; resume before stepping.")
            if run_id and run_id != self.active_run_id:
                raise ValueError("The active run changed. Refresh before stepping.")
            if self.engine.env.now >= self.engine.horizon_hours:
                return self.get_status()
            with self._inference_guard():
                self.engine.step(hours)
                done = float(self.engine.env.now) >= self.engine.horizon_hours - 1e-6
                if done and self.coordinator:
                    self.coordinator.tick(self.engine, use_claude_api=(self.active_mode == "claude_live"))
            self._persist_run_snapshot(completed=done)
            return self.get_status()

    def pause(self) -> Dict[str, Any]:
        with self.lock:
            self.paused = True
            return self.get_status()

    def resume(self) -> Dict[str, Any]:
        with self.lock:
            if not self.provider_error:
                self.paused = False
            return self.get_status()

    def reset(self, seed: Optional[int] = None, mode: Optional[str] = None) -> Dict[str, Any]:
        with self.lock:
            if seed is not None and seed < 0:
                raise ValueError("Seed must be non-negative.")
            if mode and mode not in ("ai_multi_agent", "rule_based", "claude_live", MODE):
                raise ValueError("Unknown control mode.")
            s = seed if seed is not None else self.active_seed
            m = mode if mode is not None else self.active_mode
            return self.start_new_run(seed=s, mode=m, horizon_hours=48.0, auto_run=False)

    def _create_run_record(
        self, run_id: str, seed: int, mode: str, reasoning_source: str, horizon_hours: float
    ) -> None:
        db = self.sessions()
        try:
            rec = SimulationRunRecord(
                run_id=run_id,
                seed=seed,
                mode=mode,
                reasoning_source=reasoning_source,
                status="running",
                horizon_hours=horizon_hours,
                current_sim_time_hr=0.0,
            )
            db.add(rec)
            db.commit()
        finally:
            db.close()

    def _persist_run_snapshot(self, completed: bool) -> None:
        assert self.engine is not None
        db = self.sessions()
        try:
            run_rec = db.query(SimulationRunRecord).filter(SimulationRunRecord.run_id == self.active_run_id).first()
            if not run_rec:
                return
            run_rec.current_sim_time_hr = round(float(self.engine.env.now), 2)
            run_rec.status = "failed" if self.provider_error else ("completed" if completed else ("paused" if self.paused else "running"))
            if completed:
                run_rec.completed_at = datetime.now(timezone.utc)

            # Replace incremental child logs cleanly for this run_id
            db.query(KPIResultRecord).filter(KPIResultRecord.run_id == self.active_run_id).delete()
            db.query(CoordinatorDecisionRecord).filter(CoordinatorDecisionRecord.run_id == self.active_run_id).delete()
            db.query(AgentProposalRecord).filter(AgentProposalRecord.run_id == self.active_run_id).delete()
            db.query(ProductionEventRecord).filter(ProductionEventRecord.run_id == self.active_run_id).delete()
            db.query(MaintenanceRecord).filter(MaintenanceRecord.run_id == self.active_run_id).delete()
            db.query(QualityInspectionRecord).filter(QualityInspectionRecord.run_id == self.active_run_id).delete()
            db.flush()

            kpis = compute_kpis(self.engine)
            db.add(
                KPIResultRecord(
                    run_id=self.active_run_id,
                    seed=self.engine.seed,
                    mode=self.engine.mode,
                    otif_pct=kpis["otif_pct"],
                    total_operational_cost=kpis["total_operational_cost"],
                    cost_breakdown=kpis["cost_breakdown"],
                    total_production_units=kpis["total_production_units"],
                    completed_orders=kpis["completed_orders"],
                    delayed_orders=kpis["delayed_orders"],
                    total_orders=kpis["total_orders"],
                    machine_utilisation_pct=kpis["machine_utilisation_pct"],
                    total_downtime_hr=kpis["total_downtime_hr"],
                    breakdown_count=kpis["breakdown_count"],
                    defect_rate_pct=kpis["defect_rate_pct"],
                    material_shortage_events=kpis["material_shortage_events"],
                    avg_order_completion_time_hr=kpis["avg_order_completion_time_hr"],
                    hard_constraint_violations=kpis["hard_constraint_violations"],
                )
            )

            prop_id_map: Dict[int, int] = {}
            if self.coordinator:
                for p in self.coordinator.proposals_log:
                    p_rec = AgentProposalRecord(
                        run_id=self.active_run_id,
                        mode=self.engine.mode,
                        timestamp_hr=p["timestamp_hr"],
                        agent_name=p["agent_name"],
                        reasoning_source=p["reasoning_source"],
                        factory_state_summary=p.get("factory_state_summary", {}),
                        observation=p["observation"],
                        proposed_action=p["proposed_action"],
                        action_params=p.get("action_params", {}),
                        reason=p["reason"],
                        expected_impact=p["expected_impact"],
                        urgency_score=p.get("urgency_score", 0.5),
                    )
                    db.add(p_rec)
                    db.flush()
                    prop_id_map[p["proposal_idx"]] = p_rec.id

                for d in self.coordinator.decisions_log:
                    db.add(
                        CoordinatorDecisionRecord(
                            run_id=self.active_run_id,
                            proposal_id=prop_id_map.get(d.get("proposal_idx")),
                            mode=self.engine.mode,
                            timestamp_hr=d["timestamp_hr"],
                            agent_name=d["agent_name"],
                            proposed_action=d["proposed_action"],
                            action_params=d.get("action_params", {}),
                            decision_status=d["decision_status"],
                            coordinator_reason=d["coordinator_reason"],
                            validation_passed=d["validation_passed"],
                            validation_message=d["validation_message"],
                            actual_outcome=d["actual_outcome"],
                            conflict_group=d.get("conflict_group"),
                            reasoning_source=d["reasoning_source"],
                        )
                    )
            elif self.rule_controller:
                for d in self.rule_controller.decisions_log:
                    db.add(
                        CoordinatorDecisionRecord(
                            run_id=self.active_run_id,
                            proposal_id=None,
                            mode="rule_based",
                            timestamp_hr=d["timestamp_hr"],
                            agent_name=d["agent_name"],
                            proposed_action=d["proposed_action"],
                            action_params=d.get("action_params", {}),
                            decision_status=d["decision_status"],
                            coordinator_reason=d["coordinator_reason"],
                            validation_passed=d["validation_passed"],
                            validation_message=d["validation_message"],
                            actual_outcome=d["actual_outcome"],
                            reasoning_source="rule_based_baseline",
                        )
                    )

            for ev in self.engine.events:
                db.add(
                    ProductionEventRecord(
                        run_id=self.active_run_id,
                        timestamp_hr=round(ev.timestamp_hr, 2),
                        event_type=ev.event_type,
                        machine_id=ev.machine_id,
                        order_id=ev.order_id,
                        material_id=ev.material_id,
                        severity=ev.severity,
                        message=ev.message,
                        payload=ev.payload,
                    )
                )

            for mr in self.engine.maintenance_records:
                db.add(
                    MaintenanceRecord(
                        run_id=self.active_run_id,
                        machine_id=mr["machine_id"],
                        maintenance_type=mr["maintenance_type"],
                        failure_mode=mr.get("failure_mode"),
                        start_time_hr=mr["start_time_hr"],
                        end_time_hr=mr["end_time_hr"],
                        cost=mr["cost"],
                        technician_shift=mr.get("technician_shift"),
                        notes=mr.get("notes", ""),
                    )
                )

            for qi in self.engine.quality_inspections:
                db.add(
                    QualityInspectionRecord(
                        run_id=self.active_run_id,
                        order_id=qi["order_id"],
                        machine_id=qi["machine_id"],
                        timestamp_hr=qi["timestamp_hr"],
                        inspected_qty=qi["inspected_qty"],
                        defective_qty=qi["defective_qty"],
                        lot_status=qi["lot_status"],
                        inspector_shift=qi.get("inspector_shift"),
                        notes=qi.get("notes", ""),
                    )
                )

            db.commit()
        finally:
            db.close()

    def get_status(self) -> Dict[str, Any]:
        with self.lock:
            self.ensure_initialized()
            return self._status_snapshot()

    def _status_snapshot(self):
        assert self.engine is not None
        kpis = compute_kpis(self.engine)
        now = round(float(self.engine.env.now), 2)
        return {
            "run_id": self.active_run_id,
            "preview": self.preview,
            "seed": self.active_seed,
            "mode": self.active_mode,
            "reasoning_source": reasoning_source(self.active_mode),
            "provider_error": self.provider_error,
            "model_calls": dict(self.coordinator.qwen.calls) if self.coordinator and self.coordinator.qwen else {},
            "claude_status": self.claude.status(),
            "sim_time_hr": now,
            "horizon_hours": self.engine.horizon_hours,
            "active_breakdowns": sorted(self.engine.active_breakdowns),
            "held_lots": [o.order_id for o in self.engine.factory.orders.values() if o.lot_status == "Held"],
            "m2_job": self.engine.factory.machines["M2"].current_job if self.engine.spike_available() else None,
            "open_pos": [{"po_id": po.po_id, "material_id": po.material_id, "eta": round(po.expected_arrival_hr, 2)}
                         for po in self.engine.open_pos()],
            "disruptions": self.engine.disruptions[-5:][::-1],
            "progress_pct": round((now / self.engine.horizon_hours) * 100.0, 1),
            "paused": self.paused,
            "completed": now >= self.engine.horizon_hours - 1e-6,
            "kpis": kpis,
        }

    def start_evaluation_async(
        self, num_seeds: int = 50, start_seed: int = 1, horizon_hours: float = 48.0, ai_mode: str = "ai_multi_agent",
        difficulty: str = "reference"
    ) -> Dict[str, Any]:
        if ai_mode == MODE:
            Qwen()  # Fail before spawning a benchmark worker if no local model is installed.
        if ai_mode == "claude_live" and not self.claude.is_available():
            raise ValueError(self.claude.status()["blocker"])
        with self.lock:
            if self.eval_progress["status"] == "running":
                raise ValueError("An evaluation is already running.")
            self.eval_progress = {
                "status": "running", "completed": 0, "total": num_seeds,
                "horizon_hours": horizon_hours, "error": None,
            }

        def _worker():
            try:
                def _prog(done, total):
                    self.eval_progress["completed"] = done
                    self.eval_progress["total"] = total

                res = archive_evaluation(
                    directory=self.benchmark_dir,
                    num_seeds=num_seeds,
                    difficulty=difficulty,
                    start_seed=start_seed,
                    horizon_hours=horizon_hours,
                    ai_mode=ai_mode,
                    progress_cb=_prog,
                )
                self.latest_evaluation = res
                self.eval_progress.update(status="completed", evaluation_id=res["evaluation_id"])
            except Exception as exc:
                self.eval_progress.update(status="failed", error=str(exc))

        t = threading.Thread(target=_worker, daemon=True)
        t.start()
        return self.eval_progress

    def run_client_comparison(
        self, seed: int = 42, horizon_hours: float = 48.0, ai_mode: str = "ai_multi_agent"
    ) -> Dict[str, Any]:
        """
        Runs both Rule-Based Baseline and AI Multi-Agent Control Tower on the client's
        custom factory configuration, leaving the AI run active in the dashboard.
        """
        with self.lock:
            # 1. Run baseline on the exact same client configuration & seed
            baseline = SimulationManager(self.sessions, workspace=self.workspace)
            rb_status = baseline.start_new_run(
                seed=seed, mode="rule_based", horizon_hours=horizon_hours, auto_run=True
            )
            rb_kpis = rb_status["kpis"]

            # 2. Run AI Multi-Agent (leaves AI run active across all Control Tower dashboards)
            ai_status = self.start_new_run(
                seed=seed, mode=ai_mode, horizon_hours=horizon_hours, auto_run=True
            )
            ai_kpis = ai_status["kpis"]
            assert self.engine is not None

            decisions = self.coordinator.decisions_log if self.coordinator else []
            proposals = self.coordinator.proposals_log if self.coordinator else []
            conflicts_resolved = [d for d in decisions if d.get("conflict_group")]

            otif_delta = round(ai_kpis["otif_pct"] - rb_kpis["otif_pct"], 2)
            cost_delta = round(ai_kpis["total_operational_cost"] - rb_kpis["total_operational_cost"], 2)
            defect_delta = round(ai_kpis["defect_rate_pct"] - rb_kpis["defect_rate_pct"], 2)

            insights = [
                f"OTIF Delivery changed by {otif_delta:+.2f} percentage points ({ai_kpis['otif_pct']}% AI vs {rb_kpis['otif_pct']}% Rule-Based).",
                f"Total Operational Cost changed by ${cost_delta:+,.2f} (${ai_kpis['total_operational_cost']:,.2f} AI vs ${rb_kpis['total_operational_cost']:,.2f} Rule-Based).",
                f"AI Agents processed {len(proposals)} specialist proposals, executed {sum(1 for d in decisions if d['decision_status']=='accepted')} approved actions, and resolved {len(conflicts_resolved)} cross-department conflicts with {ai_kpis['hard_constraint_violations']} hard-constraint violations.",
            ]

            return {
                "active_run": ai_status,
                "ai_kpis": ai_kpis,
                "baseline_kpis": rb_kpis,
                "deltas": {
                    "otif_pct": otif_delta,
                    "total_operational_cost": cost_delta,
                    "defect_rate_pct": defect_delta,
                    "production_units": ai_kpis["total_production_units"] - rb_kpis["total_production_units"],
                    "breakdowns": ai_kpis["breakdown_count"] - rb_kpis["breakdown_count"],
                },
                "agent_status": list(self.coordinator.latest_agent_status.values()) if self.coordinator else [],
                "decisions": decisions,
                "conflicts_resolved": conflicts_resolved,
                "machines": [m.to_dict() for m in self.engine.factory.machines.values()],
                "orders": [o.to_dict() for o in self.engine.factory.orders.values()],
                "materials": [m.to_dict() for m in self.engine.factory.inventory.materials.values()],
                "insights": insights,
            }


sim_manager = SimulationManager()
