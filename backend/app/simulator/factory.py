from dataclasses import dataclass, field
from typing import Any, Dict, List, Optional
from app.simulator.inventory import InventoryManager, MaterialStock
from app.simulator.machine import MachineState, OperatingCondition
from app.simulator.production_line import ProductionLineState
from app.services.data_loader import load_json_file


PRIORITY_WEIGHTS = {"Urgent": 4, "High": 3, "Normal": 2, "Low": 1}


@dataclass
class OrderState:
    order_id: str
    product_id: str
    product_name: str
    quality_tier: str
    quantity: int
    priority: str
    assigned_line: str
    preferred_line: str
    alternate_line: Optional[str]
    arrival_time_hr: float
    due_time_hr: float
    customer: str
    cycle_time_multiplier: float
    late_penalty_per_hr: float
    scrap_cost_per_unit: float
    rework_cost_per_unit: float
    bom: List[Dict[str, Any]]
    line_machine_routes: Dict[str, List[str]]

    status: str = "Pending"  # Pending | Queued | In Progress | Quality Hold | Ready to Dispatch | Dispatched
    completed_qty: int = 0
    good_qty: int = 0
    defective_qty: int = 0
    current_stage_idx: int = 0
    current_machine_id: Optional[str] = None
    materials_reserved: bool = False
    materials_consumed: bool = False
    lot_status: str = "Not Inspected"  # Not Inspected | Passed | Held | Reworked | Released
    started_at_hr: Optional[float] = None
    completed_at_hr: Optional[float] = None
    dispatched_at_hr: Optional[float] = None
    reschedule_count: int = 0
    priority_boost: int = 0
    extra_inspection_requested: bool = False

    @property
    def priority_rank(self) -> int:
        return PRIORITY_WEIGHTS.get(self.priority, 2) + self.priority_boost

    def active_route(self) -> List[str]:
        return self.line_machine_routes.get(self.assigned_line, [])

    def estimated_processing_hr(self, machines: Dict[str, MachineState]) -> float:
        route = self.active_route()
        total_min = 0.0
        for mid in route:
            m = machines[mid]
            total_min += m.base_processing_time_min_per_unit * self.cycle_time_multiplier * self.quantity
        # Pipeline overlap factor across stages on the same line
        overlap = 0.65 if len(route) >= 2 else 1.0
        return (total_min / 60.0) * overlap

    def to_dict(self) -> Dict[str, Any]:
        return {
            "order_id": self.order_id,
            "product_id": self.product_id,
            "product_name": self.product_name,
            "quality_tier": self.quality_tier,
            "quantity": self.quantity,
            "completed_qty": self.completed_qty,
            "good_qty": self.good_qty,
            "defective_qty": self.defective_qty,
            "priority": self.priority,
            "assigned_line": self.assigned_line,
            "alternate_line": self.alternate_line,
            "arrival_time_hr": round(self.arrival_time_hr, 2),
            "due_time_hr": round(self.due_time_hr, 2),
            "customer": self.customer,
            "status": self.status,
            "lot_status": self.lot_status,
            "materials_reserved": self.materials_reserved,
            "current_machine_id": self.current_machine_id,
            "started_at_hr": round(self.started_at_hr, 2) if self.started_at_hr is not None else None,
            "completed_at_hr": round(self.completed_at_hr, 2) if self.completed_at_hr is not None else None,
            "dispatched_at_hr": round(self.dispatched_at_hr, 2) if self.dispatched_at_hr is not None else None,
            "reschedule_count": self.reschedule_count,
        }


@dataclass
class FactoryState:
    lines: Dict[str, ProductionLineState]
    machines: Dict[str, MachineState]
    orders: Dict[str, OrderState]
    inventory: InventoryManager
    shifts: List[Dict[str, Any]]
    employees: List[Dict[str, Any]]
    products_map: Dict[str, Dict[str, Any]]
    machine_nominals: Dict[str, Dict[str, float]]
    defect_hold_threshold_pct: float = 6.0

    def current_shift(self, sim_time_hr: float) -> Dict[str, Any]:
        hour = int(sim_time_hr) % 24
        for sh in self.shifts:
            s, e = sh["start_hour_mod24"], sh["end_hour_mod24"]
            if s < e and s <= hour < e:
                return sh
            if s > e and (hour >= s or hour < e):
                return sh
        return self.shifts[0]


def build_initial_factory_state(
    machine_overrides: Optional[Dict[str, Dict[str, Any]]] = None,
    factory_config: Optional[Dict[str, Any]] = None,
    order_book: Optional[List[Dict[str, Any]]] = None,
) -> FactoryState:
    if factory_config is not None:
        machines_data = {"lines": factory_config["lines"], "machines": factory_config["machines"]}
        products_data = {"products": factory_config["products"]}
        materials_data = {"suppliers": factory_config["suppliers"], "materials": factory_config["materials"]}
        roster_data = {"shifts": factory_config["shifts"], "employees": factory_config["employees"]}
        orders_data = {"orders": factory_config["orders"]}
        defect_hold_threshold_pct = float(factory_config.get("defect_hold_threshold_pct", 6.0))
        initial_quality_alerts = factory_config.get("initial_quality_alerts", [])
    else:
        machines_data = load_json_file("synthetic/machines_config.json")
        products_data = load_json_file("synthetic/products_bom.json")
        materials_data = load_json_file("synthetic/materials_suppliers.json")
        roster_data = load_json_file("synthetic/employee_rosters.json")
        orders_data = {"orders": order_book} if order_book is not None else load_json_file("synthetic/orders.json")
        defect_hold_threshold_pct = 6.0
        initial_quality_alerts = []

    lines: Dict[str, ProductionLineState] = {}
    for l in machines_data["lines"]:
        lines[l["line_id"]] = ProductionLineState(
            line_id=l["line_id"],
            name=l["name"],
            description=l.get("description", ""),
            machine_ids=list(l["machine_ids"]),
        )

    machines: Dict[str, MachineState] = {}
    machine_nominals: Dict[str, Dict[str, float]] = {}
    for m_raw in machines_data["machines"]:
        m = dict(m_raw)
        if machine_overrides and m["machine_id"] in machine_overrides:
            m.update(machine_overrides[m["machine_id"]])
        cond = OperatingCondition(
            air_temp_k=m["nominal_air_temp_k"],
            process_temp_k=m["nominal_process_temp_k"],
            rotational_speed_rpm=m["nominal_rpm"],
            torque_nm=m["nominal_torque_nm"],
            tool_wear_min=m["initial_tool_wear_min"],
        )
        ms = MachineState(
            machine_id=m["machine_id"],
            name=m["name"],
            production_line=m["production_line"],
            stage=m["stage"],
            production_capacity_units_per_hr=m["production_capacity_units_per_hr"],
            base_processing_time_min_per_unit=m["base_processing_time_min_per_unit"],
            health_score=m["initial_health_score"],
            degradation_level=m["initial_degradation_level"],
            operating_condition=cond,
            preventive_maintenance_duration_hr=m["preventive_maintenance_duration_hr"],
            corrective_maintenance_duration_hr=m["corrective_maintenance_duration_hr"],
            pm_cost=m["pm_cost"],
            cm_cost=m["cm_cost"],
            downtime_cost_per_hr=m["downtime_cost_per_hr"],
        )
        ms.compute_failure_probability()
        machines[ms.machine_id] = ms
        machine_nominals[ms.machine_id] = {
            "air_temp": m["nominal_air_temp_k"],
            "process_temp": m["nominal_process_temp_k"],
            "rpm": m["nominal_rpm"],
            "torque": m["nominal_torque_nm"],
        }

    # Re-sync line machine_ids in case overrides moved a machine between lines
    for line in lines.values():
        line.machine_ids = [mid for mid, ms in machines.items() if ms.production_line == line.line_id]

    suppliers = {s["supplier_id"]: s for s in materials_data["suppliers"]}
    mat_stocks = {
        mat["material_id"]: MaterialStock(
            material_id=mat["material_id"],
            name=mat["name"],
            unit=mat["unit"],
            on_hand=mat["initial_stock"],
            reorder_level=mat["reorder_level"],
            reorder_quantity=mat["reorder_quantity"],
            unit_cost=mat["unit_cost"],
            holding_cost_per_unit_hr=mat["holding_cost_per_unit_hr"],
            supplier_id=mat["supplier_id"],
        )
        for mat in materials_data["materials"]
    }
    inventory = InventoryManager(mat_stocks, suppliers)

    products_map = {p["product_id"]: p for p in products_data["products"]}
    orders: Dict[str, OrderState] = {}
    for o in orders_data["orders"]:
        prod = products_map[o["product_id"]]
        orders[o["order_id"]] = make_order(o, prod)

    # Apply any client-entered initial quality alerts & defect signals
    for qa_alert in initial_quality_alerts:
        mid = qa_alert.get("machine_id")
        if mid in machines:
            obs_pct = float(qa_alert.get("observed_defect_pct", 0.0))
            machines[mid].initial_defect_bias = max(0.0, (obs_pct - 2.0) / 100.0)
            machines[mid].active_alerts.append(
                f"Client QA signal: {obs_pct:.1f}% defect rate ({qa_alert.get('notes', 'inspection alert')})"
            )

    return FactoryState(
        lines=lines,
        machines=machines,
        orders=orders,
        inventory=inventory,
        shifts=roster_data["shifts"],
        employees=roster_data["employees"],
        products_map=products_map,
        machine_nominals=machine_nominals,
        defect_hold_threshold_pct=defect_hold_threshold_pct,
    )


def make_order(o: Dict[str, Any], prod: Dict[str, Any]) -> OrderState:
    return OrderState(
        order_id=o["order_id"],
        product_id=o["product_id"],
        product_name=prod["name"],
        quality_tier=prod["quality_tier"],
        quantity=o["quantity"],
        priority=o["priority"],
        assigned_line=o["assigned_line"],
        preferred_line=prod["preferred_line"],
        alternate_line=prod.get("alternate_line"),
        arrival_time_hr=o["arrival_time_hr"],
        due_time_hr=o["due_time_hr"],
        customer=o["customer"],
        cycle_time_multiplier=prod["cycle_time_multiplier"],
        late_penalty_per_hr=prod["late_penalty_per_hr"],
        scrap_cost_per_unit=prod["scrap_cost_per_unit"],
        rework_cost_per_unit=prod["rework_cost_per_unit"],
        bom=prod["bom"],
        line_machine_routes=prod["line_machine_routes"],
    )
