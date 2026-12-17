from typing import Any, Dict, List
from sqlalchemy.orm import Session

from app.agents.claude_adapter import ClaudeAdapter
from app.agents.maintenance_agent import MaintenanceAgent
from app.agents.materials_agent import MaterialsAgent
from app.agents.quality_agent import QualityAgent
from app.agents.scheduling_agent import SchedulingAgent
from app.models.db_models import (
    BOMItem,
    EmployeeRoster,
    EmployeeShift,
    FactorySettingsRecord,
    InventoryItem,
    MachineConfig,
    Product,
    ProductionLine,
    ProductionOrderRecord,
    Supplier,
)
from app.models.schemas import ClientFactoryBulkUpdate
from app.services.ai4i import machine_check
from app.services.data_loader import load_json_file
from app.simulator.simulation_engine import SimulationEngine


def load_factory_config_from_db(db: Session) -> Dict[str, Any]:
    lines_rows = db.query(ProductionLine).all()
    machines_rows = db.query(MachineConfig).order_by(MachineConfig.machine_id).all()
    products_rows = db.query(Product).order_by(Product.product_id).all()
    suppliers_rows = db.query(Supplier).order_by(Supplier.supplier_id).all()
    materials_rows = db.query(InventoryItem).order_by(InventoryItem.material_id).all()
    shifts_rows = db.query(EmployeeShift).order_by(EmployeeShift.shift_id).all()
    employees_rows = db.query(EmployeeRoster).order_by(EmployeeRoster.employee_id).all()
    orders_rows = db.query(ProductionOrderRecord).order_by(ProductionOrderRecord.arrival_time_hr, ProductionOrderRecord.order_id).all()
    settings_row = db.query(FactorySettingsRecord).first()

    # Build line machine lists from current DB machines
    line_machines_map: Dict[str, List[str]] = {l.line_id: [] for l in lines_rows}
    for m in machines_rows:
        line_machines_map.setdefault(m.production_line, []).append(m.machine_id)

    lines = [
        {
            "line_id": l.line_id,
            "name": l.name,
            "description": l.description,
            "machine_ids": line_machines_map.get(l.line_id, []),
        }
        for l in lines_rows
    ]

    machines = [
        {
            "machine_id": m.machine_id,
            "name": m.name,
            "production_line": m.production_line,
            "stage": m.stage,
            "production_capacity_units_per_hr": m.production_capacity_units_per_hr,
            "base_processing_time_min_per_unit": m.base_processing_time_min_per_unit,
            "initial_health_score": m.initial_health_score,
            "initial_degradation_level": m.initial_degradation_level,
            "initial_tool_wear_min": m.initial_tool_wear_min,
            "nominal_air_temp_k": m.nominal_air_temp_k,
            "nominal_process_temp_k": m.nominal_process_temp_k,
            "nominal_rpm": m.nominal_rpm,
            "nominal_torque_nm": m.nominal_torque_nm,
            "preventive_maintenance_duration_hr": m.preventive_maintenance_duration_hr,
            "corrective_maintenance_duration_hr": m.corrective_maintenance_duration_hr,
            "pm_cost": m.pm_cost,
            "cm_cost": m.cm_cost,
            "downtime_cost_per_hr": m.downtime_cost_per_hr,
        }
        for m in machines_rows
    ]

    line_routes = {
        "LINE-A": line_machines_map.get("LINE-A", ["M1", "M2", "M3"]),
        "LINE-B": line_machines_map.get("LINE-B", ["M4", "M5"]),
    }

    products = [
        {
            "product_id": p.product_id,
            "name": p.name,
            "quality_tier": p.quality_tier,
            "preferred_line": p.preferred_line,
            "alternate_line": p.alternate_line,
            "line_machine_routes": line_routes,
            "cycle_time_multiplier": p.cycle_time_multiplier,
            "unit_revenue": p.unit_revenue,
            "late_penalty_per_hr": p.late_penalty_per_hr,
            "scrap_cost_per_unit": p.scrap_cost_per_unit,
            "rework_cost_per_unit": p.rework_cost_per_unit,
            "bom": [{"material_id": b.material_id, "qty_per_unit": b.qty_per_unit} for b in p.bom_items],
        }
        for p in products_rows
    ]

    suppliers = [
        {
            "supplier_id": s.supplier_id,
            "name": s.name,
            "standard_lead_time_hr": s.standard_lead_time_hr,
            "expedited_lead_time_hr": s.expedited_lead_time_hr,
            "expedite_surcharge": s.expedite_surcharge,
            "reliability": s.reliability,
        }
        for s in suppliers_rows
    ]

    materials = [
        {
            "material_id": mat.material_id,
            "name": mat.name,
            "unit": mat.unit,
            "initial_stock": mat.initial_stock,
            "reorder_level": mat.reorder_level,
            "reorder_quantity": mat.reorder_quantity,
            "unit_cost": mat.unit_cost,
            "holding_cost_per_unit_hr": mat.holding_cost_per_unit_hr,
            "supplier_id": mat.supplier_id,
        }
        for mat in materials_rows
    ]

    shifts = [
        {
            "shift_id": sh.shift_id,
            "name": sh.name,
            "start_hour_mod24": sh.start_hour_mod24,
            "end_hour_mod24": sh.end_hour_mod24,
            "operators_available": sh.operators_available,
            "maintenance_techs_available": sh.maintenance_techs_available,
            "qa_inspectors_available": sh.qa_inspectors_available,
            "hourly_rate_multiplier": sh.hourly_rate_multiplier,
        }
        for sh in shifts_rows
    ]

    employees = [
        {
            "employee_id": emp.employee_id,
            "name": emp.name,
            "role": emp.role,
            "shift_id": emp.shift_id,
            "certified_lines": emp.certified_lines,
        }
        for emp in employees_rows
    ]

    orders = [
        {
            "order_id": o.order_id,
            "product_id": o.product_id,
            "quantity": o.quantity,
            "priority": o.priority,
            "assigned_line": o.assigned_line,
            "arrival_time_hr": o.arrival_time_hr,
            "due_time_hr": o.due_time_hr,
            "customer": o.customer,
        }
        for o in orders_rows
    ]

    return {
        "company_name": settings_row.company_name if settings_row else "MX1 Precision Manufacturing",
        "defect_hold_threshold_pct": settings_row.defect_hold_threshold_pct if settings_row else 6.0,
        "initial_quality_alerts": settings_row.initial_quality_alerts if settings_row else [],
        "lines": lines,
        "machines": machines,
        "products": products,
        "suppliers": suppliers,
        "materials": materials,
        "shifts": shifts,
        "employees": employees,
        "orders": orders,
    }


def save_client_bulk_config(db: Session, payload: ClientFactoryBulkUpdate) -> Dict[str, Any]:
    settings_row = db.query(FactorySettingsRecord).first()
    if not settings_row:
        settings_row = FactorySettingsRecord(id=1)
        db.add(settings_row)
    settings_row.company_name = payload.company_name
    settings_row.defect_hold_threshold_pct = payload.defect_hold_threshold_pct
    settings_row.initial_quality_alerts = [a.model_dump() for a in payload.initial_quality_alerts]

    if payload.machines is not None:
        for m_in in payload.machines:
            mc = db.query(MachineConfig).filter(MachineConfig.machine_id == m_in.machine_id).first()
            if mc:
                mc.name = m_in.name
                mc.production_line = m_in.production_line
                mc.production_capacity_units_per_hr = m_in.production_capacity_units_per_hr
                mc.base_processing_time_min_per_unit = m_in.base_processing_time_min_per_unit
                mc.initial_health_score = m_in.initial_health_score
                mc.initial_degradation_level = round(max(0.0, 100.0 - m_in.initial_health_score), 2)
                mc.initial_tool_wear_min = m_in.initial_tool_wear_min
                mc.nominal_torque_nm = m_in.nominal_torque_nm
                mc.nominal_rpm = m_in.nominal_rpm
                mc.nominal_air_temp_k = m_in.nominal_air_temp_k
                mc.nominal_process_temp_k = m_in.nominal_process_temp_k
                mc.pm_cost = m_in.pm_cost
                mc.cm_cost = m_in.cm_cost
                mc.downtime_cost_per_hr = m_in.downtime_cost_per_hr

    if payload.materials is not None:
        for mat_in in payload.materials:
            mat = db.query(InventoryItem).filter(InventoryItem.material_id == mat_in.material_id).first()
            if mat:
                mat.name = mat_in.name
                mat.unit = mat_in.unit
                mat.initial_stock = mat_in.initial_stock
                mat.reorder_level = mat_in.reorder_level
                mat.reorder_quantity = mat_in.reorder_quantity
                mat.unit_cost = mat_in.unit_cost
                mat.holding_cost_per_unit_hr = mat_in.holding_cost_per_unit_hr
                mat.supplier_id = mat_in.supplier_id

    if payload.products is not None:
        material_ids = {m.material_id for m in db.query(InventoryItem).all()}
        for p_in in payload.products:
            components = {b.material_id for b in p_in.bom}
            if len(components) != len(p_in.bom) or not components.issubset(material_ids):
                raise ValueError(f"Invalid or repeated material for {p_in.product_id}.")
            prod = db.query(Product).filter(Product.product_id == p_in.product_id).first()
            if prod:
                prod.name = p_in.name
                prod.quality_tier = p_in.quality_tier
                prod.preferred_line = p_in.preferred_line
                prod.alternate_line = p_in.alternate_line
                prod.cycle_time_multiplier = p_in.cycle_time_multiplier
                prod.unit_revenue = p_in.unit_revenue
                prod.late_penalty_per_hr = p_in.late_penalty_per_hr
                prod.scrap_cost_per_unit = p_in.scrap_cost_per_unit
                prod.rework_cost_per_unit = p_in.rework_cost_per_unit
                db.query(BOMItem).filter(BOMItem.product_id == p_in.product_id).delete()
                db.flush()
                for b in p_in.bom:
                    db.add(BOMItem(product_id=p_in.product_id, material_id=b.material_id, qty_per_unit=b.qty_per_unit))

    if payload.orders is not None:
        valid_products = {p.product_id for p in db.query(Product).all()}
        valid_lines = {m.production_line for m in db.query(MachineConfig).all()}
        if len({o.order_id for o in payload.orders}) != len(payload.orders):
            raise ValueError("Order IDs must be unique.")
        if any(o.assigned_line not in valid_lines for o in payload.orders):
            raise ValueError("Choose a valid production line.")
        db.query(ProductionOrderRecord).delete()
        db.flush()
        for o_in in payload.orders:
            if o_in.product_id not in valid_products:
                raise ValueError(f"Unknown product_id '{o_in.product_id}' on order '{o_in.order_id}'")
            db.add(ProductionOrderRecord(**o_in.model_dump()))

    db.commit()
    return load_factory_config_from_db(db)


def apply_client_preset(db: Session, preset: str) -> Dict[str, Any]:
    if preset == "full_synthetic_demo":
        machines_data = load_json_file("synthetic/machines_config.json")
        mat_data = load_json_file("synthetic/materials_suppliers.json")
        prod_data = load_json_file("synthetic/products_bom.json")
        order_data = load_json_file("synthetic/orders.json")

        for m in machines_data["machines"]:
            mc = db.query(MachineConfig).filter(MachineConfig.machine_id == m["machine_id"]).first()
            if mc:
                for k, v in m.items():
                    setattr(mc, k, v)
        for mat in mat_data["materials"]:
            mi = db.query(InventoryItem).filter(InventoryItem.material_id == mat["material_id"]).first()
            if mi:
                for k, v in mat.items():
                    setattr(mi, k, v)
        db.query(ProductionOrderRecord).delete()
        db.flush()
        for o in order_data["orders"]:
            db.add(ProductionOrderRecord(**o))
        for p in prod_data["products"]:
            prod = db.query(Product).filter(Product.product_id == p["product_id"]).first()
            if prod:
                prod.quality_tier = p["quality_tier"]
                prod.preferred_line = p["preferred_line"]
                prod.alternate_line = p.get("alternate_line")
                prod.cycle_time_multiplier = p["cycle_time_multiplier"]
                db.query(BOMItem).filter(BOMItem.product_id == p["product_id"]).delete()
                db.flush()
                for b in p["bom"]:
                    db.add(BOMItem(product_id=p["product_id"], material_id=b["material_id"], qty_per_unit=b["qty_per_unit"]))
        sr = db.query(FactorySettingsRecord).first()
        if sr:
            sr.company_name = "MX1 Precision Manufacturing"
            sr.defect_hold_threshold_pct = 6.0
            sr.initial_quality_alerts = []
        db.commit()
        return load_factory_config_from_db(db)

    if preset == "clean_client_starter":
        # A focused 6-order realistic starter scenario ideal for live client entry & immediate conflict demonstration
        sr = db.query(FactorySettingsRecord).first()
        if sr:
            sr.company_name = "Client Custom Factory"
            sr.defect_hold_threshold_pct = 5.5
            sr.initial_quality_alerts = [
                {"machine_id": "M2", "observed_defect_pct": 7.5, "notes": "Elevated surface burrs on recent assembly shift"}
            ]
        db.query(ProductionOrderRecord).delete()
        db.flush()
        starter_orders = [
            {"order_id": "CL-201", "product_id": "PRD-AX100", "quantity": 20, "priority": "Urgent", "assigned_line": "LINE-A", "arrival_time_hr": 0.0, "due_time_hr": 6.5, "customer": "Apex Robotics"},
            {"order_id": "CL-202", "product_id": "PRD-VL200", "quantity": 24, "priority": "High", "assigned_line": "LINE-A", "arrival_time_hr": 0.0, "due_time_hr": 11.0, "customer": "Metro Hydraulics"},
            {"order_id": "CL-203", "product_id": "PRD-SN300", "quantity": 18, "priority": "Urgent", "assigned_line": "LINE-B", "arrival_time_hr": 0.0, "due_time_hr": 7.0, "customer": "VoltGrid Energy"},
            {"order_id": "CL-204", "product_id": "PRD-AX100", "quantity": 25, "priority": "Normal", "assigned_line": "LINE-A", "arrival_time_hr": 1.0, "due_time_hr": 16.0, "customer": "Apex Robotics"},
            {"order_id": "CL-205", "product_id": "PRD-GB400", "quantity": 30, "priority": "High", "assigned_line": "LINE-B", "arrival_time_hr": 2.0, "due_time_hr": 18.0, "customer": "Nordic Drive"},
            {"order_id": "CL-206", "product_id": "PRD-VL200", "quantity": 22, "priority": "Normal", "assigned_line": "LINE-A", "arrival_time_hr": 3.0, "due_time_hr": 22.0, "customer": "Delta Pumps"},
        ]
        for o in starter_orders:
            db.add(ProductionOrderRecord(**o))

        # Tight coil & seal inventory to demonstrate proactive Materials Agent planning
        coil = db.query(InventoryItem).filter(InventoryItem.material_id == "MAT-COIL").first()
        if coil:
            coil.initial_stock = 32.0
        m2 = db.query(MachineConfig).filter(MachineConfig.machine_id == "M2").first()
        if m2:
            m2.initial_health_score = 54.0
            m2.initial_degradation_level = 46.0
            m2.initial_tool_wear_min = 165.0
        db.commit()
        return load_factory_config_from_db(db)

    raise ValueError(f"Unknown preset '{preset}'")


def analyse_client_factory(db: Session) -> Dict[str, Any]:
    """
    Runs pre-simulation multi-agent diagnostics on the client's entered factory configuration.
    """
    cfg = load_factory_config_from_db(db)
    engine = SimulationEngine(run_id="PREFLIGHT-CHECK", seed=42, mode="ai_multi_agent", horizon_hours=48.0, factory_config=cfg)
    # Mark arrival_time==0 orders as Queued for preflight visibility
    for o in engine.factory.orders.values():
        o.status = "Queued"

    claude = ClaudeAdapter()
    maint = MaintenanceAgent(claude)
    qual = QualityAgent(claude)
    sched = SchedulingAgent(claude)
    mats = MaterialsAgent(claude)

    # 1. Machine risk diagnostics
    machine_diagnostics = []
    for m in engine.factory.machines.values():
        wear = m.operating_condition.tool_wear_min
        wt = wear * m.operating_condition.torque_nm
        risk_level = "CRITICAL" if (wear >= 170 or m.health_score < 50 or m.failure_probability >= 0.30) else (
            "ELEVATED" if (wear >= 130 or m.health_score < 68 or m.failure_probability >= 0.15) else "LOW"
        )
        check = machine_check(m)
        recommendation = ("Review maintenance needs before production" if risk_level != "LOW"
                          else "No simulator maintenance warning")
        if check["status"] == "review":
            recommendation = "Inspect the flagged operating conditions before starting. " + recommendation
        elif check["status"] == "outside":
            recommendation = "Verify sensor values outside the AI4I training range. " + recommendation
        machine_diagnostics.append(
            {
                "machine_id": m.machine_id,
                "name": m.name,
                "line": m.production_line,
                "health_score": m.health_score,
                "tool_wear_min": wear,
                "wear_torque": round(wt, 1),
                "failure_probability": m.failure_probability,
                "risk_level": risk_level,
                "ai4i": check,
                "recommendation": recommendation,
            }
        )

    # 2. BOM Explosion & Material Deficit Analysis
    total_required: Dict[str, float] = {}
    for o in engine.factory.orders.values():
        for b in o.bom:
            total_required[b["material_id"]] = total_required.get(b["material_id"], 0.0) + b["qty_per_unit"] * o.quantity

    material_diagnostics = []
    for mid, stock in engine.factory.inventory.materials.items():
        req = round(total_required.get(mid, 0.0), 2)
        deficit = round(max(0.0, req - stock.on_hand), 2)
        status = "SHORTAGE RISK" if deficit > 0 else ("LOW BUFFER" if (stock.on_hand - req) < stock.reorder_level * 0.5 else "SUFFICIENT")
        material_diagnostics.append(
            {
                "material_id": mid,
                "name": stock.name,
                "unit": stock.unit,
                "on_hand": stock.on_hand,
                "total_bom_required": req,
                "deficit": deficit,
                "status": status,
                "recommendation": (
                    f"Replenish at least +{deficit:.1f} {stock.unit} (expedite if Urgent order impacted)"
                    if deficit > 0
                    else "Current stock covers entered order book"
                ),
            }
        )

    # 3. Line Capacity vs Deadline Slack Diagnostics
    line_hours: Dict[str, float] = {"LINE-A": 0.0, "LINE-B": 0.0}
    at_risk_orders = []
    for o in engine.factory.orders.values():
        est_hr = o.estimated_processing_hr(engine.factory.machines)
        line_hours[o.assigned_line] = line_hours.get(o.assigned_line, 0.0) + est_hr
        slack = o.due_time_hr - o.arrival_time_hr - est_hr
        if slack < 4.0 or o.priority == "Urgent":
            at_risk_orders.append(
                {
                    "order_id": o.order_id,
                    "product_id": o.product_id,
                    "priority": o.priority,
                    "assigned_line": o.assigned_line,
                    "due_time_hr": o.due_time_hr,
                    "est_processing_hr": round(est_hr, 2),
                    "raw_slack_hr": round(slack, 2),
                }
            )

    # 4. Quality Diagnostics
    quality_diagnostics = {
        "defect_hold_threshold_pct": cfg["defect_hold_threshold_pct"],
        "initial_quality_alerts": cfg["initial_quality_alerts"],
        "high_tier_orders": sum(1 for o in engine.factory.orders.values() if o.quality_tier == "H"),
        "degraded_machines": [m.machine_id for m in engine.factory.machines.values() if m.health_score < 60.0],
    }

    # 5. Live Specialist Proposals at t=0
    specialist_findings = {
        "Maintenance Agent": maint.analyze(engine, use_claude_api=False),
        "Quality Agent": qual.analyze(engine, use_claude_api=False),
        "Scheduling Agent": sched.analyze(engine, use_claude_api=False),
        "Materials Agent": mats.analyze(engine, use_claude_api=False),
    }

    # Detect conflicts cleanly
    conflicts = []
    high_risk_machines = {d["machine_id"] for d in machine_diagnostics if d["risk_level"] in ("CRITICAL", "ELEVATED")}
    for ao in at_risk_orders:
        route = engine.factory.orders[ao["order_id"]].active_route()
        overlap = [m for m in route if m in high_risk_machines]
        if overlap:
            conflicts.append(
                f"Conflict on {', '.join(overlap)}: Maintenance recommends PM due to high wear/degradation, "
                f"while Scheduling needs {', '.join(overlap)} for {ao['priority']} order {ao['order_id']} (due {ao['due_time_hr']}h)."
            )
    for md in material_diagnostics:
        if md["deficit"] > 0:
            conflicts.append(
                f"Supply Constraint on {md['material_id']}: Total BOM demand ({md['total_bom_required']} {md['unit']}) "
                f"exceeds on-hand stock ({md['on_hand']} {md['unit']}) by {md['deficit']} {md['unit']}."
            )
    if cfg["initial_quality_alerts"] or quality_diagnostics["degraded_machines"]:
        conflicts.append(
            f"Quality Risk: Degraded machines ({', '.join(quality_diagnostics['degraded_machines']) or 'None'}) and client QA signals "
            f"require inline screening against {cfg['defect_hold_threshold_pct']}% hold threshold."
        )

    return {
        "company_name": cfg["company_name"],
        "summary": {
            "total_orders": len(engine.factory.orders),
            "total_units": sum(o.quantity for o in engine.factory.orders.values()),
            "line_workload_hr": {k: round(v, 2) for k, v in line_hours.items()},
            "critical_machines": sum(1 for d in machine_diagnostics if d["risk_level"] != "LOW"),
            "material_shortages_detected": sum(1 for d in material_diagnostics if d["deficit"] > 0),
            "conflicts_detected": len(conflicts),
        },
        "machine_diagnostics": machine_diagnostics,
        "material_diagnostics": material_diagnostics,
        "at_risk_orders": at_risk_orders,
        "quality_diagnostics": quality_diagnostics,
        "conflicts": conflicts,
        "specialist_findings": specialist_findings,
    }
