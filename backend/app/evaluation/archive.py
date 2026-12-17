"""One immutable, independently replayable ZIP per completed experiment."""
from datetime import datetime, timezone
from hashlib import sha256
import json
from pathlib import Path
import re
from uuid import uuid4
from zipfile import ZIP_DEFLATED, ZipFile

from sqlalchemy.engine import make_url

from app.config import DATA_DIR, ROOT_DIR, get_settings
from app.evaluation.comparison import run_paired_evaluation
from app.evaluation.synthetic import generate_plant
from app.evaluation.monthly import MONTH_HOURS, monthly_orders


def archive_dir() -> Path:
    settings = get_settings()
    if settings.benchmark_dir:
        return settings.benchmark_dir
    db = make_url(settings.database_url)
    if db.get_backend_name() == "sqlite" and db.database:
        return Path(db.database + ".benchmarks").resolve()
    return ROOT_DIR / "evaluations.benchmarks"


def _json(data) -> bytes:
    return json.dumps(data, separators=(",", ":"), allow_nan=False).encode()


def _episode(result: dict, run_id: str) -> dict:
    engine = result["engine"]
    proposals = result.get("proposals", [])
    timeline = []
    for i, decision in enumerate(result["decisions"]):
        idx = decision.get("proposal_idx")
        proposal = proposals[idx] if idx is not None else {}
        timeline.append({
            **decision, "decision_id": i + 1,
            "agent_reason": proposal.get("reason", ""),
            "factory_state_summary": proposal.get("factory_state_summary", {}),
        })
    return {
        "run": {"run_id": run_id, "seed": result["seed"], "mode": result["mode"],
                "reasoning_source": result["reasoning_source"], "status": "completed",
                "horizon_hours": engine.horizon_hours, "current_sim_time_hr": float(engine.env.now)},
        "kpis": result["kpis"], "proposals": proposals, "timeline": timeline,
        "events": result["events"], "constraint_failures": sorted(engine.constraint_failures),
        "machine_intervals": engine.timeline,
        "closing_stock": {k: m.to_dict() for k, m in engine.factory.inventory.materials.items()},
    }


def archive_evaluation(*, directory: Path | None = None, **options) -> dict:
    folder = directory or archive_dir()
    folder.mkdir(parents=True, exist_ok=True)
    eid = "EVAL-" + uuid4().hex
    temp = folder / (eid + ".partial")
    try:
        with ZipFile(temp, "x", ZIP_DEFLATED, compresslevel=5) as archive:
            inputs = {}
            for file in sorted((DATA_DIR / "synthetic").glob("*.json")):
                data = file.read_bytes()
                inputs[file.name] = sha256(data).hexdigest()
                archive.writestr("inputs/" + file.name, data)

            def save(result):
                run_id = eid + "-" + result["run_id"]
                episode = _episode(result, run_id)
                archive.writestr(run_id + ".json", _json(episode))
                if result["mode"] != "rule_based":
                    hours = episode["run"]["horizon_hours"]
                    seed = result["seed"]
                    difficulty = options.get("difficulty", "reference")
                    if difficulty != "reference":
                        plant = generate_plant(seed, difficulty, hours)
                        archive.writestr(f"inputs/plant-S{seed}.json", _json(plant))
                        archive.writestr(f"inputs/orders-S{seed}.json", _json(plant["orders"]))
                    elif hours == MONTH_HOURS:
                        archive.writestr(f"inputs/orders-S{seed}.json", _json(monthly_orders(seed)))

            report = run_paired_evaluation(**options, save_episode=save)
            for pair in report["paired_runs"]:
                seed = pair["seed"]
                pair["ai_run_id"] = f"{eid}-AI-S{seed}"
                pair["rb_run_id"] = f"{eid}-RB-S{seed}"
            report.update(evaluation_id=eid, completed_at=datetime.now(timezone.utc).isoformat(),
                          input_sha256=inputs)
            archive.writestr("report.json", _json(report))
        temp.replace(folder / (eid + ".zip"))
        return report
    finally:
        temp.unlink(missing_ok=True)


def read_report(eid: str, directory: Path | None = None) -> dict:
    if not re.fullmatch(r"EVAL-[0-9a-f]{32}", eid):
        raise FileNotFoundError
    with ZipFile((directory or archive_dir()) / (eid + ".zip")) as archive:
        return json.loads(archive.read("report.json"))


def read_episode(run_id: str, directory: Path | None = None) -> dict:
    match = re.fullmatch(r"(EVAL-[0-9a-f]{32})-(AI|RB)-S[0-9]+", run_id)
    if not match:
        raise FileNotFoundError
    with ZipFile((directory or archive_dir()) / (match[1] + ".zip")) as archive:
        return json.loads(archive.read(run_id + ".json"))


def list_evaluations(directory: Path | None = None) -> list[dict]:
    fields = ("evaluation_id", "completed_at", "num_seeds", "start_seed", "horizon_hours", "ai_mode")
    rows = []
    for path in (directory or archive_dir()).glob("EVAL-*.zip"):
        report = read_report(path.stem, directory)
        rows.append({**{key: report[key] for key in fields}, "difficulty": report.get("difficulty", "reference")})
    return sorted(rows, key=lambda row: row["completed_at"], reverse=True)
