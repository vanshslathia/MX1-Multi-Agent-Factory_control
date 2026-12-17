from typing import Any, Dict, List
from app.evaluation.metrics import compute_kpis
from app.evaluation.monthly import FORECAST_HOURS, MONTH_HOURS, monthly_orders
from app.simulator.simulation_engine import SimulationEngine


class RuleBasedController:
    """
    Traditional rule-based factory operations baseline:
    - Fixed-interval preventive maintenance (every 10.0 runtime hours per machine)
    - FIFO order dispatch (no priority boosting or dynamic line rerouting)
    - Basic reorder-point inventory replenishment (no BOM lookahead or expediting)
    - Standard periodic quality rules (no AI coordination)
    """

    def __init__(self, pm_interval_runtime_hr: float = 10.0):
        self.pm_interval_runtime_hr = pm_interval_runtime_hr
        self.last_pm_runtime_mark: Dict[str, float] = {}
        self.decisions_log: List[Dict[str, Any]] = []

    def tick(self, engine: SimulationEngine) -> None:
        now = round(float(engine.env.now), 2)

        # 1. Fixed-interval PM check regardless of actual wear or urgent jobs
        for mid, m in engine.factory.machines.items():
            last_mark = self.last_pm_runtime_mark.get(mid, 0.0)
            if (m.total_runtime_hr - last_mark) >= self.pm_interval_runtime_hr and mid not in engine.pending_pm_machines:
                ok, msg = engine.validate_and_execute_action(
                    "Rule-Based Controller",
                    "schedule_maintenance",
                    {"machine_id": mid, "reason": f"Fixed {self.pm_interval_runtime_hr}h runtime interval PM"},
                )
                self.last_pm_runtime_mark[mid] = m.total_runtime_hr
                self.decisions_log.append(
                    {
                        "timestamp_hr": now,
                        "agent_name": "Rule-Based Controller",
                        "proposed_action": "schedule_maintenance",
                        "action_params": {"machine_id": mid},
                        "decision_status": "accepted" if ok else "rejected",
                        "coordinator_reason": "Fixed-interval maintenance rule triggered.",
                        "validation_passed": ok,
                        "validation_message": msg,
                        "actual_outcome": msg,
                        "reasoning_source": "rule_based_baseline",
                    }
                )

            # Emergency repair if stuck in Breakdown / Safety Lockout
            if m.status in ("Breakdown", "Safety Lockout") and mid not in engine.active_maintenance_machines:
                ok, msg = engine.validate_and_execute_action(
                    "Rule-Based Controller",
                    "request_emergency_maintenance",
                    {"machine_id": mid, "reason": "Rule-based corrective repair"},
                )
                self.decisions_log.append(
                    {
                        "timestamp_hr": now,
                        "agent_name": "Rule-Based Controller",
                        "proposed_action": "request_emergency_maintenance",
                        "action_params": {"machine_id": mid},
                        "decision_status": "accepted" if ok else "rejected",
                        "coordinator_reason": "Reactive breakdown repair rule.",
                        "validation_passed": ok,
                        "validation_message": msg,
                        "actual_outcome": msg,
                        "reasoning_source": "rule_based_baseline",
                    }
                )

        # 2. Basic reorder-level inventory replenishment (standard PO only, no BOM lookahead)
        for mat_id, mat in engine.factory.inventory.materials.items():
            has_open_po = any(not po.delivered for po in mat.open_pos)
            if mat.on_hand <= mat.reorder_level and not has_open_po:
                ok, msg = engine.validate_and_execute_action(
                    "Rule-Based Controller",
                    "request_replenishment",
                    {"material_id": mat_id, "quantity": mat.reorder_quantity, "expedited": False},
                )
                self.decisions_log.append(
                    {
                        "timestamp_hr": now,
                        "agent_name": "Rule-Based Controller",
                        "proposed_action": "request_replenishment",
                        "action_params": {"material_id": mat_id, "expedited": False},
                        "decision_status": "accepted" if ok else "rejected",
                        "coordinator_reason": "Static reorder-point threshold rule.",
                        "validation_passed": ok,
                        "validation_message": msg,
                        "actual_outcome": msg,
                        "reasoning_source": "rule_based_baseline",
                    }
                )


def run_rule_based_episode(
    seed: int,
    horizon_hours: float = 48.0,
    run_id: str | None = None,
    machine_overrides: Dict[str, Dict[str, Any]] | None = None,
    order_book: list[dict] | None = None,
    factory_config: dict | None = None,
) -> Dict[str, Any]:
    rid = run_id or f"RB-S{seed}"
    controller = RuleBasedController()
    if horizon_hours == MONTH_HOURS and order_book is None and factory_config is None:
        order_book = monthly_orders(seed)
    engine = SimulationEngine(
        order_book=order_book,
        factory_config=factory_config,
        forecast_hours=FORECAST_HOURS if horizon_hours == MONTH_HOURS else float("inf"),
        run_id=rid,
        seed=seed,
        mode="rule_based",
        horizon_hours=horizon_hours,
        machine_overrides=machine_overrides,
        controller_callback=controller.tick,
    )
    engine.run_all()
    kpis = compute_kpis(engine)
    return {
        "run_id": rid,
        "seed": seed,
        "mode": "rule_based",
        "reasoning_source": "rule_based_baseline",
        "kpis": kpis,
        "decisions": controller.decisions_log,
        "events": [e.to_dict() for e in engine.events],
        "engine": engine,
    }
