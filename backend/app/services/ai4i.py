"""AI4I snapshot classifier. Read-only, independent of the SimPy failure generator."""
from functools import lru_cache
import json
import math
from struct import pack, unpack

from app.config import DATA_DIR

MODEL_PATH = DATA_DIR / "external" / "ai4i_tree.json"
SENSORS = ("air_temp_k", "process_temp_k", "rotational_speed_rpm", "torque_nm", "tool_wear_min")


def features(reading: dict) -> dict[str, float]:
    # Only information available before inspecting the outcome.
    sensors = {k: float(reading[k]) for k in SENSORS}
    air, process, rpm, torque, wear = sensors.values()
    return {
        **sensors,
        "temp_delta_k": round(process - air, 6),
        "power_watts": torque * rpm * math.pi / 30,
        "wear_torque": wear * torque,
    }


@lru_cache(maxsize=1)
def model() -> dict:
    return json.loads(MODEL_PATH.read_text(encoding="utf-8"))


def classify(reading: dict, artifact: dict | None = None) -> dict:
    """Follow the exported CART splits, including sklearn's float32 input rounding."""
    data = artifact if artifact is not None else model()
    values = features(reading)
    outside = [k for k, (lo, hi) in data["ranges"].items() if not lo <= values[k] <= hi]
    node = data["tree"]
    path = []
    while "feature" in node:
        key = node["feature"]
        value = values[key]
        cutoff = node["threshold"]
        left = unpack("f", pack("f", value))[0] <= cutoff
        path.append({"feature": key, "value": round(value, 4), "threshold": round(cutoff, 5),
                     "operator": "<=" if left else ">"})
        node = node["left" if left else "right"]
    # A tie goes to class 0, as in sklearn. Do not act on unsupported sensor values.
    flag = node["failures"] * 2 > node["rows"]
    return {
        "status": "outside" if outside else ("review" if flag else "no_flag"),
        "outside": outside,
        "samples": node["rows"], "failures": node["failures"],
        "path": path,
        "features": {k: round(v, 4) for k, v in values.items()},
    }


def machine_check(machine) -> dict:
    return classify(machine.operating_condition.to_dict())


def public_report() -> dict:
    data = model()
    return {k: data[k] for k in ("report", "examples", "ranges")}
