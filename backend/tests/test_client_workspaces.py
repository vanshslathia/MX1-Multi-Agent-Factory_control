"""Separate signups start empty and keep their own plant after re-login and restart."""
from fastapi.testclient import TestClient

from app.main import app
from app.services.workspaces import _clients


def test_client_factory_isolation():
    with TestClient(app) as c:
        def auth(email, register=True):
            response = c.post("/api/auth/" + ("register" if register else "login"),
                              json={"email": email, "password": "Testing1234", "full_name": "Test"})
            response.raise_for_status()
            return {"Authorization": "Bearer " + response.json()["access_token"]}

        def get(path, headers):
            r = c.get("/api/" + path, headers=headers)
            r.raise_for_status()
            return r.json()

        a = auth("first@example.test")
        b = auth("second@example.test")
        demo = c.post("/api/auth/login", json={
            "email": "client@mx1-factory.local", "password": "MX1Client!2026"}).json()
        shared = {"Authorization": "Bearer " + demo["access_token"]}
        original = get("client/config", shared)
        assert original["shared_demo"] and original["orders"]
        for h in (a, b):
            cfg = get("client/config", h)
            assert not cfg["shared_demo"] and cfg["company_name"] == ""
            assert cfg["orders"] == cfg["initial_quality_alerts"] == []
            assert len(cfg["machines"]) == 5 and all(m["initial_health_score"] for m in cfg["machines"])
            assert len(cfg["materials"]) == 6 and not any(m["initial_stock"] for m in cfg["materials"])
            assert get("simulation/status", h)["sim_time_hr"] == 0
            assert get("factory/orders", h)["orders"] == []
            assert get("decisions", h) == {"runs": [], "decisions": []}
            assert get("simulation/results", h) is None
        c.post("/api/client/preset/full_synthetic_demo", headers=a).raise_for_status()
        assert len(get("factory/orders", a)["orders"]) == 24
        c.put("/api/client/config", headers=a, json={"company_name": "Plant One"}).raise_for_status()
        r = c.post("/api/client/run", headers=a, json={"seed": 42, "horizon_hours": 24})
        r.raise_for_status()
        run = r.json()["active_run"]["run_id"]
        assert get("simulation/status", a)["sim_time_hr"] == 24
        assert get("simulation/status", b)["sim_time_hr"] == 0
        assert get("agents/decisions", b)["decisions"] == []
        assert c.get(f"/api/simulation/{run}/replay", headers=b).status_code == 404
        assert get("client/config", shared) == original
        _clients.clear()
        a = auth("first@example.test", register=False)
        assert get("client/config", a)["company_name"] == "Plant One"
        assert len(get("client/config", a)["orders"]) == 24
        assert get(f"simulation/{run}/replay", a)["run"]["run_id"] == run
        assert get("client/config", b)["orders"] == []
        assert get("decisions", b)["runs"] == []
