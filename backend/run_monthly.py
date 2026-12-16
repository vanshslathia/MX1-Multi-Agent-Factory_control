"""Run the monthly local protocol without touching the interactive database."""
import json

from app.config import PROJECT_ROOT
from app.evaluation.archive import archive_evaluation
from app.evaluation.monthly import MONTH_HOURS


if __name__ == "__main__":
    directory = PROJECT_ROOT / "output" / "benchmarks"
    report = archive_evaluation(directory=directory, num_seeds=50, start_seed=1,
                                horizon_hours=MONTH_HOURS, ai_mode="ai_multi_agent",
                                progress_cb=lambda i, n: print(f"Completed {i}/{n} pairs", flush=True))
    path = directory / report["evaluation_id"]
    path.with_suffix(".json").write_text(json.dumps(report, indent=2), encoding="utf8")
    print(path.with_suffix(".zip"))
    print(json.dumps(report["summary"], indent=2))
