import json
from zipfile import ZipFile

import pytest
from fastapi.testclient import TestClient
from pydantic import ValidationError

from app.config import get_settings
from app.evaluation.archive import archive_evaluation, list_evaluations
from app.evaluation.monthly import monthly_orders, demand_digest
from app.main import app
from app.models.schemas import EvaluationRequest, SimulationStartRequest
from app.services.simulation_manager import sim_manager


def test_month_window_and_seed():
    orders = monthly_orders(42)
    assert orders == monthly_orders(42) and orders != monthly_orders(41)
    assert len({o["order_id"] for o in orders}) == 360
    assert {int(o["arrival_time_hr"] // 24) for o in orders} == set(range(30))
    assert all(0 <= o["arrival_time_hr"] < o["due_time_hr"] <= 720 for o in orders)
    assert EvaluationRequest(horizon_hours=720).horizon_hours == 720
    for value in (0, 200, 719, 721):
        with pytest.raises(ValidationError):
            EvaluationRequest(horizon_hours=value)
    with pytest.raises(ValidationError):
        SimulationStartRequest(horizon_hours=720)


def test_persist_both_arms_read_without_active_state(tmp_path, monkeypatch):
    monkeypatch.setattr(get_settings(), "benchmark_dir", tmp_path)
    with TestClient(app) as client:
        headers = {"Authorization": "Bearer " + client.post("/api/auth/login", json={
            "email": "operator@mx1-factory.local", "password": "MX1Control!2026"}).json()["access_token"]}
        assert client.get("/api/simulation/benchmarks").status_code == 401
        original = sim_manager.active_run_id
        report = archive_evaluation(num_seeds=1, start_seed=42, horizon_hours=720)
        short = archive_evaluation(num_seeds=1, start_seed=42, horizon_hours=48)
        monkeypatch.setattr(sim_manager, "latest_evaluation", None)
        assert sim_manager.active_run_id == original
        assert client.get("/api/simulation/results", headers=headers).json() == short
        assert len(client.get("/api/simulation/benchmarks", headers=headers).json()) == 2
        eid = report["evaluation_id"]
        assert client.get("/api/simulation/results", headers=headers, params={"evaluation_id":eid}).json() == report
        row = report["paired_runs"][0]
        with ZipFile(tmp_path / (eid + ".zip")) as z:
            assert demand_digest(json.loads(z.read("inputs/orders-S42.json"))) == row["demand_sha256"]
        for side in ("ai", "rb"):
            rid = row[side+"_run_id"]
            path = f"/api/simulation/{rid}/replay"
            assert client.get(path).status_code == 401
            data = client.get(path, headers=headers).json()
            assert data["run"]["current_sim_time_hr"] == 720
            assert data["kpis"]["total_orders"] == 360
            assert data["kpis"]["hard_constraint_violations"] == 0
            assert data["events"] and data["timeline"] and data["machine_intervals"]
            if side == "ai":
                assert len(data["timeline"]) == len(data["proposals"])
                assert all(d["agent_reason"] and d["coordinator_reason"] and d["actual_outcome"] for d in data["timeline"])
                assert any(d["tradeoff"] for d in data["timeline"])
        assert client.get(f"/api/simulation/{eid}-AI-S999/replay", headers=headers).status_code == 404
        assert client.get("/api/simulation/results?evaluation_id=..",headers=headers).status_code == 404


def test_failed_experiment_never_publishes_partial_logs(tmp_path, monkeypatch):
    monkeypatch.setattr(get_settings(), "benchmark_dir", tmp_path)
    def fail(*args):
        raise RuntimeError("Test interruption")
    with pytest.raises(RuntimeError, match="Test interruption"):
        archive_evaluation(num_seeds=2, progress_cb=fail)
    assert list_evaluations() == []
    assert not list(tmp_path.iterdir())
