"""Reproducible order books for the 30-day paired experiment."""
from hashlib import sha256
import json

import numpy as np

from app.services.data_loader import load_json_file

MONTH_HOURS = 30 * 24
FORECAST_HOURS = 24


def monthly_orders(seed: int) -> list[dict]:
    """Repeat the sample product mix with independent quantity and timing variation.

    The simulator's machine, quality and supplier streams never affect demand.
    Each two-day intake uses the 24 templates, retaining their delivery allowances.
    """
    rng = np.random.Generator(np.random.PCG64(seed * 1009 + 53))
    templates = load_json_file("synthetic/orders.json")["orders"]
    orders = []
    for window in range(MONTH_HOURS // 48):
        for template in templates:
            shift = max(-template["arrival_time_hr"], int(rng.integers(-2, 3)) / 4)
            offset = 48 * window + shift
            orders.append({
                **template,
                "order_id": f"W{window+1:02}-{template['order_id']}",
                "quantity": max(1, template["quantity"] + int(rng.integers(-2, 3))),
                "arrival_time_hr": template["arrival_time_hr"] + offset,
                "due_time_hr": template["due_time_hr"] + offset,
            })
    return sorted(orders, key=lambda row: (row["arrival_time_hr"], row["order_id"]))


def demand_digest(orders: list[dict]) -> str:
    return sha256(json.dumps(orders, sort_keys=True, separators=(",", ":")).encode()).hexdigest()
