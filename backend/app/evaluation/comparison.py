import math
from copy import deepcopy
from typing import Any, Dict, List
import numpy as np
from scipy import stats

from app.evaluation.synthetic import generate_plant, plant_digest
from app.services.ollama import reasoning_source
from app.evaluation.ai_runner import run_ai_episode
from app.evaluation.monthly import MONTH_HOURS, monthly_orders, demand_digest
from app.evaluation.baseline import run_rule_based_episode


def _paired_ci_95(diffs: List[float]) -> Dict[str, float]:
    n = len(diffs)
    arr = np.array(diffs, dtype=float)
    mean = float(np.mean(arr))
    if n < 2:
        return {"mean_diff": round(mean, 3), "std_diff": 0.0, "ci_low": round(mean, 3), "ci_high": round(mean, 3)}
    std = float(np.std(arr, ddof=1))
    se = std / math.sqrt(n)
    t_crit = float(stats.t.ppf(0.975, df=n - 1))
    margin = t_crit * se
    # Paired t-test p-value
    if std > 1e-12:
        _, p_val = stats.ttest_1samp(arr, 0.0)
        p_value = float(p_val)
    else:
        p_value = 1.0 if abs(mean) < 1e-12 else 0.0
    return {
        "mean_diff": round(mean, 3),
        "std_diff": round(std, 3),
        "ci_low": round(mean - margin, 3),
        "ci_high": round(mean + margin, 3),
        "p_value": round(p_value, 6),
    }


def run_paired_evaluation(
    num_seeds: int = 50,
    start_seed: int = 1,
    horizon_hours: float = 48.0,
    ai_mode: str = "ai_multi_agent",
    progress_cb=None,
    save_episode=None,
    difficulty: str = "reference",
) -> Dict[str, Any]:
    paired_runs: List[Dict[str, Any]] = []
    ai_otifs: List[float] = []
    rb_otifs: List[float] = []
    ai_costs: List[float] = []
    rb_costs: List[float] = []
    ai_downtimes: List[float] = []
    rb_downtimes: List[float] = []
    ai_defects: List[float] = []
    rb_defects: List[float] = []
    ai_outputs: List[int] = []
    rb_outputs: List[int] = []

    cost_components = [
        "maintenance_cost",
        "breakdown_downtime_cost",
        "quality_inspection_cost",
        "scrap_and_rework_cost",
        "inventory_holding_cost",
        "material_procurement_cost",
        "late_delivery_penalty",
    ]
    ai_cost_comp_sums = {k: 0.0 for k in cost_components}
    rb_cost_comp_sums = {k: 0.0 for k in cost_components}
    total_violations = 0

    for idx in range(num_seeds):
        seed = start_seed + idx
        plant = None if difficulty == "reference" else generate_plant(seed, difficulty, horizon_hours)
        orders = plant["orders"] if plant else (monthly_orders(seed) if horizon_hours == MONTH_HOURS else None)
        inputs = {"factory_config": plant} if plant else {"order_book": orders}
        ai_res = run_ai_episode(seed=seed, horizon_hours=horizon_hours, mode=ai_mode, **deepcopy(inputs))
        rb_res = run_rule_based_episode(seed=seed, horizon_hours=horizon_hours, **deepcopy(inputs))
        if save_episode:
            save_episode(ai_res)
            save_episode(rb_res)

        ak = ai_res["kpis"]
        rk = rb_res["kpis"]

        # Keep the original short-run report stable. For months, calculate the
        # paired delivery statistics before rounding any individual percentage.
        if orders:
            ai_otifs.append(100 * ak["on_time_in_full_orders"] / len(orders))
            rb_otifs.append(100 * rk["on_time_in_full_orders"] / len(orders))
        else:
            ai_otifs.append(ak["otif_pct"])
            rb_otifs.append(rk["otif_pct"])
        ai_costs.append(ak["total_operational_cost"])
        rb_costs.append(rk["total_operational_cost"])
        ai_downtimes.append(ak["total_downtime_hr"])
        rb_downtimes.append(rk["total_downtime_hr"])
        ai_defects.append(ak["defect_rate_pct"])
        rb_defects.append(rk["defect_rate_pct"])
        ai_outputs.append(ak["total_production_units"])
        rb_outputs.append(rk["total_production_units"])

        for c in cost_components:
            ai_cost_comp_sums[c] += ak["cost_breakdown"][c]
            rb_cost_comp_sums[c] += rk["cost_breakdown"][c]

        total_violations += ak["hard_constraint_violations"] + rk["hard_constraint_violations"]

        paired_runs.append(
            {
                "seed": seed,
                **({"plant_sha256": plant_digest(plant)} if plant else {}),
                **({"demand_sha256": demand_digest(orders), "order_count": len(orders),
                    "ai_dispatched": ak["completed_orders"], "rb_dispatched": rk["completed_orders"],
                    "ai_on_time": ak["on_time_in_full_orders"], "rb_on_time": rk["on_time_in_full_orders"]}
                   if orders is not None else {}),
                "ai_otif_pct": ak["otif_pct"],
                "rb_otif_pct": rk["otif_pct"],
                "otif_diff_pct": round(ai_otifs[-1] - rb_otifs[-1], 2),
                "ai_total_cost": ak["total_operational_cost"],
                "rb_total_cost": rk["total_operational_cost"],
                "cost_diff": round(ak["total_operational_cost"] - rk["total_operational_cost"], 2),
                "ai_downtime_hr": ak["total_downtime_hr"],
                "rb_downtime_hr": rk["total_downtime_hr"],
                "ai_breakdowns": ak["breakdown_count"],
                "rb_breakdowns": rk["breakdown_count"],
                "ai_violations": ak["hard_constraint_violations"],
                "rb_violations": rk["hard_constraint_violations"],
            }
        )

        if progress_cb:
            progress_cb(idx + 1, num_seeds)

    otif_diffs = [a - b for a, b in zip(ai_otifs, rb_otifs)]
    cost_diffs = [a - b for a, b in zip(ai_costs, rb_costs)]
    downtime_diffs = [a - b for a, b in zip(ai_downtimes, rb_downtimes)]
    defect_diffs = [a - b for a, b in zip(ai_defects, rb_defects)]

    avg_ai_otif = float(np.mean(ai_otifs))
    avg_rb_otif = float(np.mean(rb_otifs))
    avg_ai_cost = float(np.mean(ai_costs))
    avg_rb_cost = float(np.mean(rb_costs))

    return {
        "num_seeds": num_seeds,
        "difficulty": difficulty,
        "synthetic": True,
        "start_seed": start_seed,
        "horizon_hours": horizon_hours,
        "ai_mode": ai_mode,
        "reasoning_source": reasoning_source(ai_mode),
        "summary": {
            "ai_avg_otif_pct": round(avg_ai_otif, 2),
            "rule_based_avg_otif_pct": round(avg_rb_otif, 2),
            "otif_diff_stats": _paired_ci_95(otif_diffs),
            "ai_avg_total_cost": round(avg_ai_cost, 2),
            "rule_based_avg_total_cost": round(avg_rb_cost, 2),
            "cost_diff_stats": _paired_ci_95(cost_diffs),
            "ai_avg_downtime_hr": round(float(np.mean(ai_downtimes)), 2),
            "rule_based_avg_downtime_hr": round(float(np.mean(rb_downtimes)), 2),
            "downtime_diff_stats": _paired_ci_95(downtime_diffs),
            "ai_avg_defect_rate_pct": round(float(np.mean(ai_defects)), 2),
            "rule_based_avg_defect_rate_pct": round(float(np.mean(rb_defects)), 2),
            "defect_diff_stats": _paired_ci_95(defect_diffs),
            "ai_avg_production_units": round(float(np.mean(ai_outputs)), 1),
            "rule_based_avg_production_units": round(float(np.mean(rb_outputs)), 1),
            "hard_constraint_violations": int(total_violations),
        },
        "avg_cost_breakdown": {
            c: {
                "ai": round(ai_cost_comp_sums[c] / num_seeds, 2),
                "rule_based": round(rb_cost_comp_sums[c] / num_seeds, 2),
            }
            for c in cost_components
        },
        "paired_runs": paired_runs,
    }
