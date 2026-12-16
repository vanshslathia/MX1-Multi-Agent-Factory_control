import math
from dataclasses import dataclass, field
from typing import Any, Dict, List, Optional
import numpy as np


MACHINE_STATUSES = (
    "Running",
    "Idle",
    "Degraded",
    "Under Maintenance",
    "Breakdown",
    "Safety Lockout",
)


@dataclass
class OperatingCondition:
    air_temp_k: float
    process_temp_k: float
    rotational_speed_rpm: float
    torque_nm: float
    tool_wear_min: float

    @property
    def power_watts(self) -> float:
        omega = 2.0 * math.pi * self.rotational_speed_rpm / 60.0
        return self.torque_nm * omega

    @property
    def temp_delta_k(self) -> float:
        return self.process_temp_k - self.air_temp_k

    def to_dict(self) -> Dict[str, float]:
        return {
            "air_temp_k": round(self.air_temp_k, 2),
            "process_temp_k": round(self.process_temp_k, 2),
            "temp_delta_k": round(self.temp_delta_k, 2),
            "rotational_speed_rpm": round(self.rotational_speed_rpm, 1),
            "torque_nm": round(self.torque_nm, 2),
            "tool_wear_min": round(self.tool_wear_min, 2),
            "power_watts": round(self.power_watts, 1),
        }


@dataclass
class MachineState:
    machine_id: str
    name: str
    production_line: str
    stage: str
    production_capacity_units_per_hr: float
    base_processing_time_min_per_unit: float
    health_score: float
    degradation_level: float
    operating_condition: OperatingCondition
    preventive_maintenance_duration_hr: float
    corrective_maintenance_duration_hr: float
    pm_cost: float
    cm_cost: float
    downtime_cost_per_hr: float

    status: str = "Idle"
    failure_probability: float = 0.02
    current_job: Optional[str] = None
    current_job_progress_pct: float = 0.0
    safety_lockout: bool = False
    safety_lockout_reason: Optional[str] = None
    scheduled_pm_requested: bool = False
    scheduled_pm_window_hr: Optional[float] = None

    total_runtime_hr: float = 0.0
    total_downtime_hr: float = 0.0
    breakdown_count: int = 0
    units_processed: int = 0
    last_pm_time_hr: float = 0.0
    twf_threshold_min: float = 220.0

    maintenance_history: List[Dict[str, Any]] = field(default_factory=list)
    downtime_history: List[Dict[str, Any]] = field(default_factory=list)
    active_alerts: List[str] = field(default_factory=list)
    initial_defect_bias: float = 0.0

    def reset_tool_threshold(self, rng: np.random.Generator) -> None:
        # AI4I 2020 TWF occurs randomly between 200 and 240 minutes of tool wear
        self.twf_threshold_min = float(rng.uniform(200.0, 240.0))

    def compute_failure_probability(self) -> float:
        wear = self.operating_condition.tool_wear_min
        torque = self.operating_condition.torque_nm
        wear_torque = wear * torque
        wear_risk = max(0.0, (wear - 135.0) / 100.0) * 0.45
        overstrain_risk = max(0.0, (wear_torque - 8000.0) / 4500.0) * 0.35
        thermal_risk = 0.18 if self.operating_condition.temp_delta_k < 9.0 else 0.02
        prob = min(0.95, 0.005 + wear_risk + overstrain_risk + thermal_risk)
        self.failure_probability = round(prob, 4)
        return self.failure_probability

    def can_process_job(self) -> tuple[bool, str]:
        if self.safety_lockout or self.status == "Safety Lockout":
            return False, f"Machine {self.machine_id} is under Safety Lockout: {self.safety_lockout_reason or 'safety violation'}"
        if self.status in ("Under Maintenance", "Breakdown"):
            return False, f"Machine {self.machine_id} is unavailable (status={self.status})"
        return True, "OK"

    def step_degradation(
        self,
        quality_tier: str,
        duration_hr: float,
        rng: np.random.Generator,
        nominal_air_temp: float,
        nominal_process_temp: float,
        nominal_rpm: float,
        nominal_torque: float,
    ) -> Optional[str]:
        """
        Advance AI4I 2020 physical wear and evaluate the 5 failure modes:
        TWF, HDF, PWF, OSF, RNF. Returns failure mode string if breakdown occurs.
        """
        wear_inc_per_cycle = {"L": 2.0, "M": 3.0, "H": 5.0}.get(quality_tier, 3.0)
        # Scale wear per hour of heavy machining
        cycles_equiv = max(0.4, duration_hr * 4.5)
        self.operating_condition.tool_wear_min += wear_inc_per_cycle * cycles_equiv * float(rng.uniform(0.88, 1.12))

        wear = self.operating_condition.tool_wear_min
        wear_factor = min(1.0, wear / 240.0)

        # Operating signals drift realistically as tool wears
        self.operating_condition.air_temp_k = nominal_air_temp + float(rng.normal(0.0, 0.9)) + wear_factor * 0.8
        self.operating_condition.process_temp_k = (
            nominal_process_temp + float(rng.normal(0.0, 0.5)) - wear_factor * 0.6
        )
        self.operating_condition.rotational_speed_rpm = max(
            1150.0, nominal_rpm + float(rng.normal(0.0, 55.0)) - wear_factor * 110.0
        )
        self.operating_condition.torque_nm = max(
            15.0, nominal_torque + float(rng.normal(0.0, 4.2)) + wear_factor * 14.0
        )

        # Update degradation & health score
        self.degradation_level = round(min(100.0, (wear / 225.0) * 85.0 + max(0.0, 10.0 - self.operating_condition.temp_delta_k) * 5.0), 2)
        self.health_score = round(max(0.0, 100.0 - self.degradation_level), 2)
        self.compute_failure_probability()

        # Check AI4I 2020 failure modes
        # 1. TWF: Tool Wear Failure (200-240 min threshold)
        if wear >= self.twf_threshold_min:
            return "TWF"

        # 2. OSF: Overstrain Failure (tool_wear * torque > limit by quality tier)
        osf_limits = {"L": 11000.0, "M": 12000.0, "H": 13000.0}
        if (wear * self.operating_condition.torque_nm) > osf_limits.get(quality_tier, 12000.0):
            return "OSF"

        # 3. HDF: Heat Dissipation Failure (deltaT < 8.6 K and rpm < 1380)
        if self.operating_condition.temp_delta_k < 8.6 and self.operating_condition.rotational_speed_rpm < 1380.0:
            return "HDF"

        # 4. PWF: Power Failure (< 3500 W or > 9000 W)
        power = self.operating_condition.power_watts
        if power < 3500.0 or power > 9000.0:
            return "PWF"

        # 5. RNF: Independent 0.1% random failure per process cycle
        if float(rng.random()) < 0.001 * max(1.0, cycles_equiv * 0.5):
            return "RNF"

        # Update degraded status & alerts
        self.active_alerts.clear()
        if self.health_score < 55.0 or wear > 155.0:
            if not self.safety_lockout and self.status not in ("Under Maintenance", "Breakdown"):
                self.status = "Degraded"
            self.active_alerts.append(
                f"High tool wear ({wear:.1f} min) / health={self.health_score:.1f}% - PM recommended"
            )
        return None

    def defect_probability(self, quality_tier: str) -> float:
        base = {"L": 0.015, "M": 0.022, "H": 0.028}.get(quality_tier, 0.02) + self.initial_defect_bias
        if self.health_score < 60.0:
            base += ((60.0 - self.health_score) / 60.0) * 0.14
        if self.status == "Degraded":
            base += 0.05
        return min(0.45, base)

    def apply_maintenance(self, maint_type: str, sim_time_hr: float, rng: np.random.Generator, notes: str = "") -> None:
        if maint_type == "preventive":
            self.operating_condition.tool_wear_min = float(rng.uniform(5.0, 15.0))
            self.degradation_level = round(float(rng.uniform(4.0, 9.0)), 2)
            self.health_score = round(100.0 - self.degradation_level, 2)
        else:
            # Corrective / emergency repair restores wear but slightly less fresh than planned PM or full rebuild
            self.operating_condition.tool_wear_min = float(rng.uniform(10.0, 22.0))
            self.degradation_level = round(float(rng.uniform(8.0, 15.0)), 2)
            self.health_score = round(100.0 - self.degradation_level, 2)

        self.reset_tool_threshold(rng)
        self.safety_lockout = False
        self.safety_lockout_reason = None
        self.scheduled_pm_requested = False
        self.scheduled_pm_window_hr = None
        self.last_pm_time_hr = sim_time_hr
        self.active_alerts.clear()
        self.compute_failure_probability()
        self.status = "Idle"

    def to_dict(self) -> Dict[str, Any]:
        return {
            "machine_id": self.machine_id,
            "name": self.name,
            "production_line": self.production_line,
            "stage": self.stage,
            "status": self.status,
            "health_score": round(self.health_score, 2),
            "degradation_level": round(self.degradation_level, 2),
            "failure_probability": round(self.failure_probability, 4),
            "production_capacity_units_per_hr": self.production_capacity_units_per_hr,
            "base_processing_time_min_per_unit": self.base_processing_time_min_per_unit,
            "operating_condition": self.operating_condition.to_dict(),
            "current_job": self.current_job,
            "current_job_progress_pct": round(self.current_job_progress_pct, 1),
            "safety_lockout": self.safety_lockout,
            "safety_lockout_reason": self.safety_lockout_reason,
            "scheduled_pm_requested": self.scheduled_pm_requested,
            "total_runtime_hr": round(self.total_runtime_hr, 2),
            "total_downtime_hr": round(self.total_downtime_hr, 2),
            "breakdown_count": self.breakdown_count,
            "units_processed": self.units_processed,
            "maintenance_history": self.maintenance_history[-10:],
            "downtime_history": self.downtime_history[-10:],
            "active_alerts": self.active_alerts,
        }
