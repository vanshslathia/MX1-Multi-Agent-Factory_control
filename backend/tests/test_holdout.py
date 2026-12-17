"""The frozen synthetic report is read-only, authenticated and replayable."""
import json

from fastapi.testclient import TestClient

from app.config import PROJECT_ROOT
from app.main import app


def test_frozen_report_and_replays():
    with TestClient(app) as client:
        path = "/api/simulation/holdout"
        assert client.get(path).status_code in (401, 403)
        account = client.post("/api/auth/register", json={
            "email": "archive@example.test", "password": "TestOnly1234", "full_name": "Reviewer",
        })
        headers = {"Authorization": "Bearer " + account.json()["access_token"]}
        report = client.get(path, headers=headers).json()
        assert report == json.loads((PROJECT_ROOT / "docs/holdout.json").read_text(encoding="utf8"))
        assert [p["seed"] for p in report["paired_runs"]] == list(range(73001, 73051))
        for key in ("ai_run_id", "rb_run_id"):
            run = report["paired_runs"][43][key]
            url = f"/api/simulation/{run}/replay"
            replay = client.get(url, headers=headers).json()
            assert replay["run"]["seed"] == 73044
            assert replay["timeline"]
            if key == "ai_run_id":
                assert len(replay["timeline"]) == len(replay["proposals"])
            else:
                assert replay["proposals"] == []
                assert all(d["agent_name"] == "Rule-Based Controller" for d in replay["timeline"])
            assert client.get(url.replace("73044", "73051"), headers=headers).status_code == 404
        assert client.get("/api/simulation/results", headers=headers).json() is None
        assert client.get("/api/simulation/benchmarks", headers=headers).json() == []
