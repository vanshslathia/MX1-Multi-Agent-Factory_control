from typing import Any, Dict, List, Optional, Literal
from pydantic import field_validator, BaseModel, Field, ConfigDict, model_validator


class LoginRequest(BaseModel):
    email: str
    password: str


class RegisterRequest(BaseModel):
    email: str
    full_name: str
    password: str = Field(min_length=6)


class SensorReading(BaseModel):
    # Reject target columns, identifiers and non-finite or impossible values.
    model_config = ConfigDict(extra="forbid", allow_inf_nan=False)
    air_temp_k: float = Field(gt=0, le=5000)
    process_temp_k: float = Field(gt=0, le=5000)
    rotational_speed_rpm: float = Field(ge=0, le=1_000_000)
    torque_nm: float = Field(ge=0, le=1_000_000)
    tool_wear_min: float = Field(ge=0, le=1_000_000)


class ClientMachineConfigSchema(BaseModel):
    machine_id: str
    name: str
    production_line: str
    production_capacity_units_per_hr: float = Field(gt=0)
    base_processing_time_min_per_unit: float = Field(gt=0)
    initial_health_score: float = Field(ge=0, le=100)
    initial_tool_wear_min: float = Field(ge=0, le=300)
    nominal_torque_nm: float = Field(gt=0)
    nominal_rpm: float = Field(gt=0)
    nominal_air_temp_k: float = Field(gt=250)
    nominal_process_temp_k: float = Field(gt=250)
    pm_cost: float = Field(ge=0)
    cm_cost: float = Field(ge=0)
    downtime_cost_per_hr: float = Field(ge=0)


class ClientMaterialSchema(BaseModel):
    material_id: str
    name: str
    unit: str
    initial_stock: float = Field(ge=0)
    reorder_level: float = Field(ge=0)
    reorder_quantity: float = Field(gt=0)
    unit_cost: float = Field(ge=0)
    holding_cost_per_unit_hr: float = Field(ge=0)
    supplier_id: str


class ClientBOMEntrySchema(BaseModel):
    material_id: str
    qty_per_unit: float = Field(gt=0)


class ClientProductSchema(BaseModel):
    product_id: str
    name: str
    quality_tier: Literal["L", "M", "H"]
    preferred_line: str
    alternate_line: Optional[str] = None
    cycle_time_multiplier: float = Field(gt=0)
    unit_revenue: float = Field(ge=0)
    late_penalty_per_hr: float = Field(ge=0)
    scrap_cost_per_unit: float = Field(ge=0)
    rework_cost_per_unit: float = Field(ge=0)
    bom: List[ClientBOMEntrySchema] = Field(min_length=1)


class ClientOrderSchema(BaseModel):
    model_config = ConfigDict(str_strip_whitespace=True, allow_inf_nan=False)
    order_id: str = Field(min_length=1, max_length=32)
    product_id: str
    quantity: int = Field(gt=0)
    priority: Literal["Urgent", "High", "Normal", "Low"]
    assigned_line: str
    arrival_time_hr: float = Field(ge=0)
    due_time_hr: float = Field(gt=0)
    customer: str = Field(min_length=1, max_length=120)

    @model_validator(mode="after")
    def check_window(self):
        if self.due_time_hr <= self.arrival_time_hr:
            raise ValueError("Due time must follow arrival.")
        return self


class ClientQualityAlertInput(BaseModel):
    machine_id: str
    observed_defect_pct: float = Field(ge=0, le=100)
    notes: str = ""


class ClientFactoryBulkUpdate(BaseModel):
    company_name: str = "Client Manufacturing Plant"
    defect_hold_threshold_pct: float = Field(default=6.0, gt=0.5, le=50.0)
    initial_quality_alerts: List[ClientQualityAlertInput] = Field(default_factory=list)
    machines: Optional[List[ClientMachineConfigSchema]] = None
    materials: Optional[List[ClientMaterialSchema]] = None
    products: Optional[List[ClientProductSchema]] = None
    orders: Optional[List[ClientOrderSchema]] = None


class ClientRunRequest(BaseModel):
    seed: int = Field(default=42, ge=0)
    horizon_hours: float = Field(default=48.0, ge=8.0, le=168.0)
    ai_mode: Literal["ai_multi_agent", "ollama_local", "claude_live"] = "ai_multi_agent"


class UserResponse(BaseModel):
    id: int
    email: str
    full_name: str
    role: str


class TokenResponse(BaseModel):
    access_token: str
    token_type: str = "bearer"
    user: UserResponse


class MachineUpdateRequest(BaseModel):
    name: Optional[str] = None
    production_line: Optional[str] = None
    production_capacity_units_per_hr: Optional[float] = Field(default=None, gt=0)
    base_processing_time_min_per_unit: Optional[float] = Field(default=None, gt=0)


class SimulationStartRequest(BaseModel):
    seed: int = Field(default=42, ge=0)
    mode: Literal["ai_multi_agent", "ollama_local", "claude_live", "rule_based"] = "ai_multi_agent"
    horizon_hours: float = Field(default=48.0, ge=8.0, le=168.0)
    auto_run: bool = True


class DisruptionRequest(BaseModel):
    run_id: str
    kind: Literal["m2_spike", "rush_order", "po_delay"]
    po_id: Optional[str] = None


class SimulationStepRequest(BaseModel):
    run_id: Optional[str] = None
    hours: float = Field(default=1.0, gt=0.0, le=24.0)


class EvaluationRequest(BaseModel):
    difficulty: Literal["light", "standard", "stress", "reference"] = "reference"

    @model_validator(mode="after")
    def validate_generated_hours(self):
        if self.difficulty != "reference" and self.horizon_hours not in (48, 720):
            raise ValueError("Generated plants use 48 or 720 hours.")
        return self

    num_seeds: int = Field(default=50, ge=5, le=100)
    start_seed: int = Field(default=1, ge=0)
    horizon_hours: float = Field(default=48.0, ge=12.0, le=720.0)
    ai_mode: Literal["ai_multi_agent", "ollama_local", "claude_live"] = "ai_multi_agent"

    @field_validator("horizon_hours")
    @classmethod
    def check_duration(cls, value: float) -> float:
        if 168 < value < 720:
            raise ValueError("Choose a short experiment (12–168 hours) or a complete 720-hour month.")
        return value


class AgentProposalSchema(BaseModel):
    agent_name: str
    observation: str
    proposed_action: str
    action_params: Dict[str, Any] = Field(default_factory=dict)
    reason: str
    expected_impact: str
    urgency_score: float = Field(default=0.5, ge=0.0, le=1.0)


class CoordinatorDecisionSchema(BaseModel):
    agent_name: str
    proposed_action: str
    action_params: Dict[str, Any] = Field(default_factory=dict)
    decision_status: Literal["accepted", "rejected"]
    coordinator_reason: str
    conflict_group: Optional[str] = None
