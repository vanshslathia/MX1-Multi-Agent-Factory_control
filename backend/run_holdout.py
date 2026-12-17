"""Freeze the local MX1 protocol before scoring, or reproduce its 50 pairs."""
import argparse
from hashlib import sha256
import json
from pathlib import Path
import sys

from app.config import PROJECT_ROOT, DATA_DIR
from app.evaluation.archive import archive_evaluation
from verify_monthly import verify

PROTOCOL = PROJECT_ROOT / "docs" / "holdout-protocol.json"


def protocol():
    app = PROJECT_ROOT / "backend" / "app"
    files = [p for folder in ("agents", "evaluation", "simulator") for p in (app / folder).glob("*.py")]
    files += list((DATA_DIR / "synthetic").glob("*.json"))
    files += [app / "services/data_loader.py", app / "config.py", Path(__file__).resolve(),
              PROJECT_ROOT / "backend/requirements.txt", PROJECT_ROOT / "backend/verify_monthly.py"]
    return {
        "name": "MX1 local policy holdout v1", "development_seeds": [1, 50],
        "settings": {"start_seed": 73001, "num_seeds": 50, "horizon_hours": 720,
                     "difficulty": "standard", "ai_mode": "ai_multi_agent"},
        "design": "Synthetic paired months. Both controllers receive identical generated inputs and seeds.",
        "success": "Lower OTIF difference bound above zero, upper cost difference bound below zero, zero hard violations and all 100 replay logs verified.",
        "intervals": "Two-sided 95% paired Student t intervals. Agent minus FIFO. Report every pair.",
        "disclosure": "No Claude, client data, interventions, seed filtering or tuning on these results.",
        "sha256": {p.relative_to(PROJECT_ROOT).as_posix():
                   sha256(p.read_bytes().replace(b"\r\n", b"\n")).hexdigest() for p in sorted(files)},
    }


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--freeze", action="store_true", help="Write a new protocol only if absent")
    parser.add_argument("--out", type=Path, default=PROJECT_ROOT / "output" / "holdout")
    args = parser.parse_args()
    spec = protocol()
    if args.freeze:
        with PROTOCOL.open("x", encoding="utf8", newline="\n") as f:
            f.write(json.dumps(spec, indent=2) + "\n")
        return
    if not __debug__ or json.loads(PROTOCOL.read_text(encoding="utf8")) != spec:
        sys.exit("Verification disabled or frozen inputs changed. Use the frozen revision without -O.")
    report = archive_evaluation(directory=args.out, **spec["settings"],
                                progress_cb=lambda i, n: print(f"Completed {i}/{n}", flush=True))
    path = args.out / (report["evaluation_id"] + ".zip")
    audit = verify(path)
    assert protocol() == spec
    print(path)
    print(json.dumps(audit, indent=2))
    s = report["summary"]
    print(json.dumps(s, indent=2))
    if not (s["otif_diff_stats"]["ci_low"] > 0 and s["cost_diff_stats"]["ci_high"] < 0
            and s["hard_constraint_violations"] == 0 and audit["episodes"] == 100):
        sys.exit("Holdout failed. Keep the archive and report this result.")


if __name__ == "__main__":
    main()
