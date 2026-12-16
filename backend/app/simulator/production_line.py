from dataclasses import dataclass, field
from typing import Any, Dict, List


@dataclass
class ProductionLineState:
    line_id: str
    name: str
    description: str
    machine_ids: List[str] = field(default_factory=list)

    def to_dict(self) -> Dict[str, Any]:
        return {
            "line_id": self.line_id,
            "name": self.name,
            "description": self.description,
            "machine_ids": self.machine_ids,
        }
