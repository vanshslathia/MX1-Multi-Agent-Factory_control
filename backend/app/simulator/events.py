from dataclasses import dataclass, field
from typing import Any, Dict, List, Optional


@dataclass
class SimEvent:
    timestamp_hr: float
    event_type: str
    message: str
    severity: str = "info"
    machine_id: Optional[str] = None
    order_id: Optional[str] = None
    material_id: Optional[str] = None
    payload: Dict[str, Any] = field(default_factory=dict)

    def to_dict(self) -> Dict[str, Any]:
        return {
            "timestamp_hr": round(self.timestamp_hr, 2),
            "event_type": self.event_type,
            "message": self.message,
            "severity": self.severity,
            "machine_id": self.machine_id,
            "order_id": self.order_id,
            "material_id": self.material_id,
            "payload": self.payload,
        }
