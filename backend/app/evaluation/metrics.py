from typing import Any, Dict
from app.simulator.simulation_engine import SimulationEngine


def compute_kpis(engine: SimulationEngine) -> Dict[str, Any]:
    """
    Compute all factory KPIs directly from simulator state and logged events.
    """
    engine.audit_constraints()
    orders = list(engine.factory.orders.values())
    total_orders = len(orders)
    dispatched = [o for o in orders if o.status == "Dispatched"]
    completed_orders = len(dispatched)

    on_time_in_full = 0
    delayed_orders = 0
    late_delivery_penalty = 0.0
    completion_times = []

    horizon = float(engine.env.now)

    for o in orders:
        if o.status == "Dispatched" and o.dispatched_at_hr is not None:
            completion_times.append(o.dispatched_at_hr - o.arrival_time_hr)
            if o.dispatched_at_hr <= o.due_time_hr and o.good_qty >= o.quantity:
                on_time_in_full += 1
            else:
                delayed_orders += 1
                late_hr = max(0.0, o.dispatched_at_hr - o.due_time_hr)
                late_delivery_penalty += late_hr * o.late_penalty_per_hr
        else:
            # Undispatched orders whose due date passed or remain open at horizon end
            if horizon >= o.due_time_hr:
                delayed_orders += 1
                late_hr = max(1.0, horizon - o.due_time_hr)
                late_delivery_penalty += late_hr * o.late_penalty_per_hr + (o.quantity * 12.0)

    otif_pct = (on_time_in_full / total_orders * 100.0) if total_orders > 0 else 0.0

    maintenance_cost = engine.total_maintenance_cost
    breakdown_downtime_cost = engine.total_downtime_cost
    quality_inspection_cost = engine.total_inspection_cost
    scrap_and_rework_cost = engine.total_scrap_rework_cost
    inventory_holding_cost = engine.factory.inventory.total_holding_cost
    material_procurement_cost = engine.factory.inventory.total_procurement_cost

    total_operational_cost = (
        maintenance_cost
        + breakdown_downtime_cost
        + quality_inspection_cost
        + scrap_and_rework_cost
        + inventory_holding_cost
        + material_procurement_cost
        + late_delivery_penalty
    )

    machines = list(engine.factory.machines.values())
    sim_elapsed = max(1.0, float(engine.env.now))
    total_runtime_hr = sum(m.total_runtime_hr for m in machines)
    total_downtime_hr = sum(m.total_downtime_hr for m in machines)
    breakdown_count = sum(m.breakdown_count for m in machines)
    machine_utilisation_pct = min(100.0, (total_runtime_hr / (len(machines) * sim_elapsed)) * 100.0)

    total_processed_for_defect = sum(i["inspected_qty"] for i in engine.quality_inspections)
    defect_rate_pct = (
        (engine.defective_units_total / total_processed_for_defect) * 100.0
        if total_processed_for_defect > 0
        else 0.0
    )

    avg_completion_hr = (sum(completion_times) / len(completion_times)) if completion_times else 0.0

    return {
        "otif_pct": round(otif_pct, 2),
        "total_operational_cost": round(total_operational_cost, 2),
        "cost_breakdown": {
            "maintenance_cost": round(maintenance_cost, 2),
            "breakdown_downtime_cost": round(breakdown_downtime_cost, 2),
            "quality_inspection_cost": round(quality_inspection_cost, 2),
            "scrap_and_rework_cost": round(scrap_and_rework_cost, 2),
            "inventory_holding_cost": round(inventory_holding_cost, 2),
            "material_procurement_cost": round(material_procurement_cost, 2),
            "late_delivery_penalty": round(late_delivery_penalty, 2),
        },
        "total_production_units": int(engine.completed_units_total),
        "completed_orders": int(completed_orders),
        "on_time_in_full_orders": int(on_time_in_full),
        "delayed_orders": int(delayed_orders),
        "total_orders": int(total_orders),
        "machine_utilisation_pct": round(machine_utilisation_pct, 2),
        "total_downtime_hr": round(total_downtime_hr, 2),
        "breakdown_count": int(breakdown_count),
        "defect_rate_pct": round(defect_rate_pct, 2),
        "material_shortage_events": int(engine.factory.inventory.total_shortage_events()),
        "avg_order_completion_time_hr": round(avg_completion_hr, 2),
        "hard_constraint_violations": int(engine.hard_constraint_violations),
    }
