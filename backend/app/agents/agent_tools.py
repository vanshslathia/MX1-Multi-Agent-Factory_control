from typing import Any, Dict, List
from app.simulator.simulation_engine import SimulationEngine


def get_machine_status(engine: SimulationEngine) -> List[Dict[str, Any]]:
    return [m.to_dict() for m in engine.factory.machines.values()]


def get_machine_health(engine: SimulationEngine) -> List[Dict[str, Any]]:
    shift = engine.factory.current_shift(float(engine.env.now))
    return [
        {
            "machine_id": m.machine_id,
            "name": m.name,
            "production_line": m.production_line,
            "status": m.status,
            "health_score": round(m.health_score, 2),
            "degradation_level": round(m.degradation_level, 2),
            "failure_probability": round(m.failure_probability, 4),
            "tool_wear_min": round(m.operating_condition.tool_wear_min, 2),
            "wear_torque_product": round(m.operating_condition.tool_wear_min * m.operating_condition.torque_nm, 1),
            "temp_delta_k": round(m.operating_condition.temp_delta_k, 2),
            "power_watts": round(m.operating_condition.power_watts, 1),
            "current_job": m.current_job,
            "breakdown_count": m.breakdown_count,
            "pm_cost": m.pm_cost,
            "cm_cost": m.cm_cost,
            "downtime_cost_per_hr": m.downtime_cost_per_hr,
            "available_techs_on_shift": shift["maintenance_techs_available"],
        }
        for m in engine.factory.machines.values()
    ]


def get_order_queue(engine: SimulationEngine) -> List[Dict[str, Any]]:
    now = float(engine.env.now)
    out = []
    for o in engine.planning_orders():
        if o.status == "Dispatched":
            continue
        est_hr = o.estimated_processing_hr(engine.factory.machines)
        slack_hr = o.due_time_hr - now - est_hr
        out.append(
            {
                **o.to_dict(),
                "estimated_processing_hr": round(est_hr, 2),
                "slack_hr": round(slack_hr, 2),
                "late_penalty_per_hr": o.late_penalty_per_hr,
                "priority_rank": o.priority_rank,
            }
        )
    return out


def get_inventory_status(engine: SimulationEngine) -> Dict[str, Any]:
    now = float(engine.env.now)
    upcoming_orders = sorted(
        [o for o in engine.planning_orders() if o.status in ("Pending", "Queued") and not o.materials_reserved],
        key=lambda o: (o.due_time_hr, -o.priority_rank),
    )[:6]
    projected_demand: Dict[str, float] = {}
    for o in upcoming_orders:
        for item in o.bom:
            projected_demand[item["material_id"]] = projected_demand.get(item["material_id"], 0.0) + item["qty_per_unit"] * o.quantity

    materials_view = {}
    for mid, m in engine.factory.inventory.materials.items():
        incoming_qty = sum(po.quantity for po in m.open_pos if not po.delivered)
        materials_view[mid] = {
            **m.to_dict(),
            "incoming_po_qty": round(incoming_qty, 2),
            "projected_upcoming_demand": round(projected_demand.get(mid, 0.0), 2),
        }

    return {
        "sim_time_hr": round(now, 2),
        "materials": materials_view,
        "unreserved_queued_orders": [
            {
                "order_id": o.order_id,
                "priority": o.priority,
                "due_time_hr": o.due_time_hr,
                "quantity": o.quantity,
                "bom": o.bom,
            }
            for o in upcoming_orders
        ],
    }


def get_quality_report(engine: SimulationEngine) -> Dict[str, Any]:
    recent = engine.quality_inspections[-12:]
    held_orders = [o.to_dict() for o in engine.factory.orders.values() if o.lot_status == "Held"]
    ready_orders = [o.to_dict() for o in engine.factory.orders.values() if o.status == "Ready to Dispatch"]
    degraded_machines = [
        {
            "machine_id": m.machine_id,
            "health_score": m.health_score,
            "status": m.status,
            "current_job": m.current_job,
        }
        for m in engine.factory.machines.values()
        if m.health_score < 62.0 or m.status == "Degraded"
    ]
    total_inspected = sum(r["inspected_qty"] for r in engine.quality_inspections)
    total_defects = sum(r["defective_qty"] for r in engine.quality_inspections)
    return {
        "sim_time_hr": round(float(engine.env.now), 2),
        "overall_defect_rate_pct": round((total_defects / total_inspected * 100.0) if total_inspected else 0.0, 2),
        "recent_inspections": recent,
        "held_orders": held_orders,
        "ready_orders": ready_orders,
        "degraded_machines": degraded_machines,
    }


CLAUDE_PROPOSAL_TOOL = {
    "name": "submit_agent_proposals",
    "description": "Submit structured operational proposals based on current factory telemetry.",
    "input_schema": {
        "type": "object",
        "properties": {
            "proposals": {
                "type": "array",
                "items": {
                    "type": "object",
                    "properties": {
                        "observation": {"type": "string"},
                        "proposed_action": {"type": "string"},
                        "action_params": {"type": "object"},
                        "reason": {"type": "string"},
                        "expected_impact": {"type": "string"},
                        "urgency_score": {"type": "number", "minimum": 0.0, "maximum": 1.0},
                    },
                    "required": [
                        "observation",
                        "proposed_action",
                        "action_params",
                        "reason",
                        "expected_impact",
                        "urgency_score",
                    ],
                },
            }
        },
        "required": ["proposals"],
    },
}


CLAUDE_COORDINATOR_TOOL = {
    "name": "commit_coordinator_decisions",
    "description": "Approve or reject each specialist agent proposal after resolving conflicts and evaluating KPI impact.",
    "input_schema": {
        "type": "object",
        "properties": {
            "decisions": {
                "type": "array",
                "items": {
                    "type": "object",
                    "properties": {
                        "proposal_index": {"type": "integer"},
                        "decision_status": {"type": "string", "enum": ["accepted", "rejected"]},
                        "coordinator_reason": {"type": "string"},
                        "conflict_group": {"type": "string"},
                        "tradeoff": {
                            "type": "object",
                            "description": "For each conflict supply both estimated USD options. A accepts the proposal, B rejects it.",
                            "properties": {
                                **{k: {"type": "object", "properties": {
                                    "label": {"type": "string"},
                                    "costs": {"type": "object", "additionalProperties": {"type": "number"}},
                                    "total": {"type": "number"}
                                }, "required": ["label", "costs", "total"]} for k in ("a", "b")},
                                "winner": {"type": "string", "enum": ["a", "b"]}
                            }, "required": ["a", "b", "winner"]
                        },
                    },
                    "required": ["proposal_index", "decision_status", "coordinator_reason"],
                },
            }
        },
        "required": ["decisions"],
    },
}
