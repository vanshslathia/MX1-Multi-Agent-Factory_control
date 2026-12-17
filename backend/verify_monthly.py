"""Audit a completed local monthly ZIP without rerunning or contacting a provider."""
from collections import Counter
from hashlib import sha256
import json
from pathlib import Path
from statistics import mean
import sys
from zipfile import ZipFile

from app.evaluation.synthetic import generate_plant, plant_digest
from app.evaluation.monthly import demand_digest
from app.evaluation.comparison import _paired_ci_95


def verify(path: Path):
    counts = Counter()
    delivery, cost = [], []
    with ZipFile(path) as z:
        report = json.loads(z.read("report.json"))
        assert report["horizon_hours"] == 720 and report["num_seeds"] == 50
        assert report["reasoning_source"] == "local_policy_fallback"
        assert [p["seed"] for p in report["paired_runs"]] == list(range(report["start_seed"], report["start_seed"] + 50))
        for file, digest in report["input_sha256"].items():
            assert sha256(z.read("inputs/" + file)).hexdigest() == digest
        for pair in report["paired_runs"]:
            seed = pair["seed"]
            orders = json.loads(z.read(f"inputs/orders-S{seed}.json"))
            if "plant_sha256" in pair:
                plant = json.loads(z.read(f"inputs/plant-S{seed}.json"))
                assert plant_digest(plant) == pair["plant_sha256"]
                assert plant == generate_plant(seed, report["difficulty"], 720)
                assert plant["orders"] == orders
            assert len(orders) == 360 and demand_digest(orders) == pair["demand_sha256"]
            assert len({o["order_id"] for o in orders}) == 360
            assert {int(o["arrival_time_hr"] // 24) for o in orders} == set(range(30))
            assert all(o["arrival_time_hr"] < o["due_time_hr"] <= 720 for o in orders)
            for side in ("ai", "rb"):
                run_id = pair[side+"_run_id"]
                data = json.loads(z.read(run_id + ".json"))
                run, kpis = data["run"], data["kpis"]
                assert run["seed"] == seed and run["run_id"] == run_id
                assert run["mode"] == ("ai_multi_agent" if side == "ai" else "rule_based")
                assert run["current_sim_time_hr"] == run["horizon_hours"] == 720
                assert kpis["total_orders"] == 360
                assert kpis["completed_orders"] == pair[side+"_dispatched"]
                assert kpis["on_time_in_full_orders"] == pair[side+"_on_time"]
                assert kpis["total_operational_cost"] == pair[side+"_total_cost"]
                assert kpis["hard_constraint_violations"] == pair[side+"_violations"] == 0
                assert not data["constraint_failures"]
                arrivals = {e["order_id"]: e["timestamp_hr"] for e in data["events"] if e["event_type"] == "order_arrival"}
                assert arrivals == {o["order_id"]: o["arrival_time_hr"] for o in orders}
                assert all(m["on_hand"] >= m["reserved"] >= 0 for m in data["closing_stock"].values())
                ends = {}
                for b in data["machine_intervals"]:
                    assert b["start"] >= ends.get(b["machine_id"], 0)
                    ends[b["machine_id"]] = 720 if b["end"] is None else b["end"]
                assert data["timeline"]
                if side == "ai":
                    assert len(data["proposals"]) == len(data["timeline"])
                    assert {d["proposal_idx"] for d in data["timeline"]} == set(range(len(data["proposals"])))
                for d in data["timeline"]:
                    assert d["coordinator_reason"] and d["validation_message"] and d["actual_outcome"]
                    if d["decision_status"] == "accepted":
                        assert d["validation_passed"]
                    if side == "ai":
                        prop = data["proposals"][d["proposal_idx"]]
                        for key in ("timestamp_hr", "agent_name", "proposed_action", "action_params", "observation"):
                            assert d[key] == prop[key]
                        assert d["agent_reason"] == prop["reason"]
                        if d["conflict_group"]:
                            assert d["tradeoff"]["winner"] in ("a", "b")
                            counts["conflicts"] += 1
                counts[side+"_decisions"] += len(data["timeline"])
                counts["events"] += len(data["events"])
                counts["episodes"] += 1
            delivery.append(100 * pair["ai_on_time"] / 360 - 100 * pair["rb_on_time"] / 360)
            cost.append(pair["ai_total_cost"] - pair["rb_total_cost"])
            counts["otif_wins"] += delivery[-1] > 0
            counts["cost_wins"] += cost[-1] < 0
            counts["both_wins"] += delivery[-1] > 0 and cost[-1] < 0
        for key, series in (("otif", delivery), ("cost", cost)):
            assert _paired_ci_95(series) == report["summary"][key+"_diff_stats"]
        for side in ("ai", "rb"):
            counts[side+"_avg_dispatched"] = mean(p[side+"_dispatched"] for p in report["paired_runs"])
    return dict(counts)


if __name__ == "__main__":
    if not __debug__:
        raise RuntimeError("Run without -O to enable all verification checks")
    print(json.dumps(verify(Path(sys.argv[1])), indent=2))
