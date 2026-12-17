"""Generate synthetic benchmark inputs without inspecting any client database."""
from hashlib import sha256
import json

import numpy as np

from app.evaluation.monthly import MONTH_HOURS, monthly_orders
from app.services.data_loader import load_json_file

# The same random draws are used for each difficulty, changing only load and buffers.
PROFILES = {
    "light": (0.80, 1.20, -12),
    "standard": (1.0, 1.0, 0),
    "stress": (1.20, 0.80, 20),
}


def plant_digest(plant):
    return sha256(json.dumps(plant, sort_keys=True, separators=(",", ":"),
                             allow_nan=False).encode()).hexdigest()


def generate_plant(seed: int, difficulty: str, hours: int = MONTH_HOURS) -> dict:
    if difficulty not in PROFILES or seed < 0 or hours not in (48, MONTH_HOURS):
        raise ValueError("Choose a nonnegative seed, valid load and 48 or 720 hours.")
    size, buffer, extra_wear = PROFILES[difficulty]
    plant = {"_synthetic_label": "SYNTHETIC · MX1 v1", "seed": seed,
             "difficulty": difficulty, "hours": int(hours), "defect_hold_threshold_pct": 6.0}
    for name in ("machines_config", "products_bom", "materials_suppliers", "employee_rosters"):
        template = load_json_file(f"synthetic/{name}.json")
        plant.update({k: v for k, v in template.items() if not k.startswith("_")})
    rng = np.random.Generator(np.random.PCG64(seed * 1009 + 71))
    for m in plant["machines"]:
        change = int(rng.integers(-10, 11)) + extra_wear
        m["initial_tool_wear_min"] = max(0, m["initial_tool_wear_min"] + change)
        m["initial_health_score"] = min(100, m["initial_health_score"] - change * 0.3)
        m["initial_degradation_level"] = round(100 - m["initial_health_score"], 2)
        m["nominal_torque_nm"] = round(m["nominal_torque_nm"] + float(rng.uniform(-1, 1)), 2)
    for mat in plant["materials"]:
        mat["initial_stock"] = round(mat["initial_stock"] * buffer * rng.uniform(.9, 1.1))
    for supplier in plant["suppliers"]:
        supplier["standard_lead_time_hr"] += int(rng.integers(-2, 3)) / 4
    for product in plant["products"]:
        for part in product["bom"]:
            if part["material_id"] in ("MAT-AL6061", "MAT-SS316"):
                part["qty_per_unit"] = round(part["qty_per_unit"] * rng.uniform(.95, 1.05), 2)
    employees = []
    for shift in plant["shifts"]:
        shift["maintenance_techs_available"] = int(rng.choice([1, 2, 2]))
        shift["qa_inspectors_available"] = int(rng.choice([1, 2]))
        for k, role in (("operators_available", "Machine Operator"),
                        ("maintenance_techs_available", "Maintenance Technician"),
                        ("qa_inspectors_available", "QA Inspector")):
            for _ in range(shift[k]):
                i = len(employees) + 1
                employees.append({"employee_id": f"SYN-{i:03}", "name": f"Synthetic worker {i}",
                                  "role": role, "shift_id": shift["shift_id"],
                                  "certified_lines": ["LINE-A", "LINE-B"]})
    plant["employees"] = employees
    plant["orders"] = [dict(o, quantity=max(1, round(o["quantity"] * size)))
                       for o in monthly_orders(seed) if o["arrival_time_hr"] < hours]
    return plant
