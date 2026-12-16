from datetime import datetime, timezone
from sqlalchemy import (
    Boolean,
    Column,
    DateTime,
    Float,
    ForeignKey,
    Integer,
    JSON,
    String,
    Text,
    Index,
)
from sqlalchemy.orm import relationship
from app.database.session import Base


def utc_now():
    return datetime.now(timezone.utc)


class User(Base):
    __tablename__ = "users"

    id = Column(Integer, primary_key=True, index=True)
    email = Column(String(150), unique=True, nullable=False, index=True)
    full_name = Column(String(120), nullable=False)
    role = Column(String(40), nullable=False, default="operator")
    password_hash = Column(String(256), nullable=False)
    is_active = Column(Boolean, default=True, nullable=False)
    created_at = Column(DateTime(timezone=True), default=utc_now)


class ProductionLine(Base):
    __tablename__ = "production_lines"

    line_id = Column(String(32), primary_key=True)
    name = Column(String(120), nullable=False)
    description = Column(Text, default="")
    machines = relationship("MachineConfig", back_populates="line")


class MachineConfig(Base):
    __tablename__ = "machines"

    machine_id = Column(String(32), primary_key=True)
    name = Column(String(120), nullable=False)
    production_line = Column(String(32), ForeignKey("production_lines.line_id"), nullable=False, index=True)
    stage = Column(String(64), nullable=False)
    production_capacity_units_per_hr = Column(Float, nullable=False)
    base_processing_time_min_per_unit = Column(Float, nullable=False)
    initial_health_score = Column(Float, nullable=False, default=90.0)
    initial_degradation_level = Column(Float, nullable=False, default=10.0)
    initial_tool_wear_min = Column(Float, nullable=False, default=30.0)
    nominal_air_temp_k = Column(Float, nullable=False, default=300.0)
    nominal_process_temp_k = Column(Float, nullable=False, default=310.0)
    nominal_rpm = Column(Float, nullable=False, default=1540.0)
    nominal_torque_nm = Column(Float, nullable=False, default=40.0)
    preventive_maintenance_duration_hr = Column(Float, nullable=False, default=1.2)
    corrective_maintenance_duration_hr = Column(Float, nullable=False, default=3.5)
    pm_cost = Column(Float, nullable=False, default=320.0)
    cm_cost = Column(Float, nullable=False, default=1500.0)
    downtime_cost_per_hr = Column(Float, nullable=False, default=420.0)

    line = relationship("ProductionLine", back_populates="machines")


class Product(Base):
    __tablename__ = "products"

    product_id = Column(String(32), primary_key=True)
    name = Column(String(120), nullable=False)
    quality_tier = Column(String(4), nullable=False, default="M")
    preferred_line = Column(String(32), ForeignKey("production_lines.line_id"), nullable=False)
    alternate_line = Column(String(32), ForeignKey("production_lines.line_id"), nullable=True)
    cycle_time_multiplier = Column(Float, nullable=False, default=1.0)
    unit_revenue = Column(Float, nullable=False, default=200.0)
    late_penalty_per_hr = Column(Float, nullable=False, default=35.0)
    scrap_cost_per_unit = Column(Float, nullable=False, default=65.0)
    rework_cost_per_unit = Column(Float, nullable=False, default=25.0)

    bom_items = relationship("BOMItem", back_populates="product", cascade="all, delete-orphan")


class Supplier(Base):
    __tablename__ = "suppliers"

    supplier_id = Column(String(32), primary_key=True)
    name = Column(String(120), nullable=False)
    standard_lead_time_hr = Column(Float, nullable=False)
    expedited_lead_time_hr = Column(Float, nullable=False)
    expedite_surcharge = Column(Float, nullable=False, default=120.0)
    reliability = Column(Float, nullable=False, default=0.95)


class InventoryItem(Base):
    __tablename__ = "inventory"

    material_id = Column(String(32), primary_key=True)
    name = Column(String(120), nullable=False)
    unit = Column(String(16), nullable=False)
    initial_stock = Column(Float, nullable=False)
    reorder_level = Column(Float, nullable=False)
    reorder_quantity = Column(Float, nullable=False)
    unit_cost = Column(Float, nullable=False)
    holding_cost_per_unit_hr = Column(Float, nullable=False)
    supplier_id = Column(String(32), ForeignKey("suppliers.supplier_id"), nullable=False)


class BOMItem(Base):
    __tablename__ = "bills_of_materials"

    id = Column(Integer, primary_key=True, autoincrement=True)
    product_id = Column(String(32), ForeignKey("products.product_id"), nullable=False, index=True)
    material_id = Column(String(32), ForeignKey("inventory.material_id"), nullable=False, index=True)
    qty_per_unit = Column(Float, nullable=False)

    product = relationship("Product", back_populates="bom_items")


class EmployeeShift(Base):
    __tablename__ = "employee_shifts"

    shift_id = Column(String(32), primary_key=True)
    name = Column(String(80), nullable=False)
    start_hour_mod24 = Column(Integer, nullable=False)
    end_hour_mod24 = Column(Integer, nullable=False)
    operators_available = Column(Integer, nullable=False)
    maintenance_techs_available = Column(Integer, nullable=False)
    qa_inspectors_available = Column(Integer, nullable=False)
    hourly_rate_multiplier = Column(Float, nullable=False, default=1.0)


class EmployeeRoster(Base):
    __tablename__ = "employee_rosters"

    employee_id = Column(String(32), primary_key=True)
    name = Column(String(100), nullable=False)
    role = Column(String(64), nullable=False)
    shift_id = Column(String(32), ForeignKey("employee_shifts.shift_id"), nullable=False, index=True)
    certified_lines = Column(JSON, nullable=False, default=list)


class ProductionOrderRecord(Base):
    __tablename__ = "production_orders"

    order_id = Column(String(32), primary_key=True)
    product_id = Column(String(32), ForeignKey("products.product_id"), nullable=False)
    quantity = Column(Integer, nullable=False)
    priority = Column(String(24), nullable=False, default="Normal")
    assigned_line = Column(String(32), ForeignKey("production_lines.line_id"), nullable=False)
    arrival_time_hr = Column(Float, nullable=False, default=0.0)
    due_time_hr = Column(Float, nullable=False)
    customer = Column(String(120), nullable=False)


class FactorySettingsRecord(Base):
    __tablename__ = "factory_settings"

    id = Column(Integer, primary_key=True, default=1)
    company_name = Column(String(150), nullable=False, default="MX1 Precision Manufacturing")
    defect_hold_threshold_pct = Column(Float, nullable=False, default=6.0)
    initial_quality_alerts = Column(JSON, nullable=False, default=list)


class SimulationRunRecord(Base):
    __tablename__ = "simulation_runs"

    run_id = Column(String(64), primary_key=True)
    seed = Column(Integer, nullable=False, index=True)
    mode = Column(String(32), nullable=False, index=True)  # ai_multi_agent | claude_live | rule_based
    reasoning_source = Column(String(64), nullable=False, default="local_policy_fallback")
    status = Column(String(32), nullable=False, default="created")
    horizon_hours = Column(Float, nullable=False, default=48.0)
    current_sim_time_hr = Column(Float, nullable=False, default=0.0)
    experiment_batch_id = Column(String(64), nullable=True, index=True)
    created_at = Column(DateTime(timezone=True), default=utc_now)
    completed_at = Column(DateTime(timezone=True), nullable=True)

    kpi_result = relationship("KPIResultRecord", back_populates="run", uselist=False, cascade="all, delete-orphan")


class MaintenanceRecord(Base):
    __tablename__ = "maintenance_records"

    id = Column(Integer, primary_key=True, autoincrement=True)
    run_id = Column(String(64), ForeignKey("simulation_runs.run_id"), nullable=False, index=True)
    machine_id = Column(String(32), nullable=False, index=True)
    maintenance_type = Column(String(32), nullable=False)  # preventive | corrective | emergency
    failure_mode = Column(String(32), nullable=True)
    start_time_hr = Column(Float, nullable=False)
    end_time_hr = Column(Float, nullable=False)
    cost = Column(Float, nullable=False)
    technician_shift = Column(String(32), nullable=True)
    notes = Column(Text, default="")


class QualityInspectionRecord(Base):
    __tablename__ = "quality_inspections"

    id = Column(Integer, primary_key=True, autoincrement=True)
    run_id = Column(String(64), ForeignKey("simulation_runs.run_id"), nullable=False, index=True)
    order_id = Column(String(32), nullable=False, index=True)
    machine_id = Column(String(32), nullable=False)
    timestamp_hr = Column(Float, nullable=False)
    inspected_qty = Column(Integer, nullable=False)
    defective_qty = Column(Integer, nullable=False)
    lot_status = Column(String(24), nullable=False)  # Passed | Held | Reworked | Released
    inspector_shift = Column(String(32), nullable=True)
    notes = Column(Text, default="")


class ProductionEventRecord(Base):
    __tablename__ = "production_events"

    id = Column(Integer, primary_key=True, autoincrement=True)
    run_id = Column(String(64), ForeignKey("simulation_runs.run_id"), nullable=False, index=True)
    timestamp_hr = Column(Float, nullable=False, index=True)
    event_type = Column(String(48), nullable=False, index=True)
    machine_id = Column(String(32), nullable=True)
    order_id = Column(String(32), nullable=True)
    material_id = Column(String(32), nullable=True)
    severity = Column(String(16), nullable=False, default="info")
    message = Column(Text, nullable=False)
    payload = Column(JSON, nullable=False, default=dict)


class AgentProposalRecord(Base):
    __tablename__ = "agent_proposals"

    id = Column(Integer, primary_key=True, autoincrement=True)
    run_id = Column(String(64), ForeignKey("simulation_runs.run_id"), nullable=False, index=True)
    mode = Column(String(32), nullable=False, index=True)
    timestamp_hr = Column(Float, nullable=False, index=True)
    agent_name = Column(String(48), nullable=False, index=True)
    reasoning_source = Column(String(64), nullable=False)
    factory_state_summary = Column(JSON, nullable=False, default=dict)
    observation = Column(Text, nullable=False)
    proposed_action = Column(String(64), nullable=False)
    action_params = Column(JSON, nullable=False, default=dict)
    reason = Column(Text, nullable=False)
    expected_impact = Column(Text, nullable=False)
    urgency_score = Column(Float, nullable=False, default=0.5)


class CoordinatorDecisionRecord(Base):
    __tablename__ = "coordinator_decisions"

    id = Column(Integer, primary_key=True, autoincrement=True)
    run_id = Column(String(64), ForeignKey("simulation_runs.run_id"), nullable=False, index=True)
    proposal_id = Column(Integer, ForeignKey("agent_proposals.id"), nullable=True)
    mode = Column(String(32), nullable=False, index=True)
    timestamp_hr = Column(Float, nullable=False, index=True)
    agent_name = Column(String(48), nullable=False, index=True)
    proposed_action = Column(String(64), nullable=False)
    action_params = Column(JSON, nullable=False, default=dict)
    decision_status = Column(String(24), nullable=False, index=True)  # accepted | rejected
    coordinator_reason = Column(Text, nullable=False)
    validation_passed = Column(Boolean, nullable=False, default=True)
    validation_message = Column(Text, nullable=False, default="OK")
    actual_outcome = Column(Text, nullable=False, default="")
    conflict_group = Column(String(64), nullable=True)
    reasoning_source = Column(String(64), nullable=False, default="local_policy_fallback")


class KPIResultRecord(Base):
    __tablename__ = "kpi_results"

    id = Column(Integer, primary_key=True, autoincrement=True)
    run_id = Column(String(64), ForeignKey("simulation_runs.run_id"), unique=True, nullable=False)
    seed = Column(Integer, nullable=False, index=True)
    mode = Column(String(32), nullable=False, index=True)
    otif_pct = Column(Float, nullable=False)
    total_operational_cost = Column(Float, nullable=False)
    cost_breakdown = Column(JSON, nullable=False, default=dict)
    total_production_units = Column(Integer, nullable=False)
    completed_orders = Column(Integer, nullable=False)
    delayed_orders = Column(Integer, nullable=False)
    total_orders = Column(Integer, nullable=False)
    machine_utilisation_pct = Column(Float, nullable=False)
    total_downtime_hr = Column(Float, nullable=False)
    breakdown_count = Column(Integer, nullable=False)
    defect_rate_pct = Column(Float, nullable=False)
    material_shortage_events = Column(Integer, nullable=False)
    avg_order_completion_time_hr = Column(Float, nullable=False)
    hard_constraint_violations = Column(Integer, nullable=False, default=0)

    run = relationship("SimulationRunRecord", back_populates="kpi_result")


Index("ix_decisions_run_agent", CoordinatorDecisionRecord.run_id, CoordinatorDecisionRecord.agent_name)
Index("ix_events_run_time", ProductionEventRecord.run_id, ProductionEventRecord.timestamp_hr)
