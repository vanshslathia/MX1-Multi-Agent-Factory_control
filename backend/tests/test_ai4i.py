"""Check the shipped tree against UCI itself, without requiring training packages."""
from collections import Counter
import csv
from hashlib import sha256

from fastapi.testclient import TestClient

from app.main import app
from app.services.ai4i import MODEL_PATH, SENSORS, classify, model, public_report


def test_reproduce_held_out_results_and_sources():
    source = MODEL_PATH.with_name("ai4i2020.csv")
    report = public_report()["report"]
    assert sha256(source.read_bytes()).hexdigest() == report["sha256"]
    with source.open(encoding="utf-8-sig", newline="") as f:
        rows = list(csv.reader(f))[1:]
    assert len(rows) == report["rows"] == 10000
    assert sum(int(r[8]) for r in rows) == report["failures"] == 339
    counts = Counter()
    for index, row in enumerate(rows):
        if index // 100 % 5 != 4:
            continue
        reading = dict(zip(SENSORS, map(float, row[3:8])))
        result = classify(reading)
        fail = row[8] == "1"
        alert = result["status"] == "review"
        counts[("t" if alert == fail else "f") + ("p" if alert else "n")] += 1
        if result["status"] == "outside":
            counts["outside"] += 1
            counts["outside_failures"] += fail
    assert counts == dict(tp=44, fp=3, fn=17, tn=1936, outside=16, outside_failures=3)
    assert {k: report["screen"][k] for k in ("tp", "fp", "fn", "tn")} == {
        k: counts[k] for k in ("tp", "fp", "fn", "tn")}
    assert report["outside"] == counts["outside"]
    assert report["outside_failures"] == counts["outside_failures"]
    for example in model()["examples"].values():
        idx = example["udi"] - 1
        assert idx // 100 % 5 == 4
        assert example["reading"] == dict(zip(SENSORS, map(float, rows[idx][3:8])))
        assert example["failure"] == (rows[idx][8] == "1")


def test_classifier_never_uses_targets_and_warns_on_extrapolation():
    e = model()["examples"]["detected"]["reading"]
    result = classify(e)
    assert result["status"] == "review"
    assert result["samples"] == result["failures"] == 40
    assert result["path"][-1]["feature"] == "power_watts"
    assert result == classify(dict(e, TWF=1, PWF=0, UDI=0, **{"Machine failure": 0}))
    assert classify(dict(e, torque_nm=45))["status"] == "no_flag"
    outside = classify(dict(e, torque_nm=100))
    assert outside["status"] == "outside" and "torque_nm" in outside["outside"]


def test_client_ai4i_read_only_sandbox_and_preflight():
    with TestClient(app) as c:
        endpoint = "/api/maintenance/ai4i"
        assert c.get(endpoint).status_code == 401
        assert c.post(endpoint + "/check", json={}).status_code == 401
        login = c.post("/api/auth/register", json={
            "email": "model-test@example.test", "full_name": "Tester", "password": "Testing1234"})
        c.headers["Authorization"] = "Bearer " + login.json()["access_token"]
        cfg = c.get("/api/client/config").json()
        start = c.get("/api/simulation/status").json()
        assert start["sim_time_hr"] == 0 and not cfg["orders"]
        report = c.get(endpoint).json()
        for key, sample in report["examples"].items():
            resp = c.post(endpoint + "/check", json=sample["reading"])
            assert resp.json()["status"] == ("review" if key in ("detected", "false_alarm") else "no_flag")
        reading = report["examples"]["detected"]["reading"]
        for invalid in ({}, dict(reading, TWF=1), dict(reading, tool_wear_min=-1)):
            assert c.post(endpoint + "/check", json=invalid).status_code == 422
        assert c.get("/api/simulation/status").json() == start
        assert c.get("/api/client/config").json() == cfg
        assert c.get("/api/decisions").json()["runs"] == []
        m = cfg["machines"][1]
        m.update(nominal_air_temp_k=reading["air_temp_k"], nominal_process_temp_k=reading["process_temp_k"],
                 nominal_torque_nm=reading["torque_nm"], nominal_rpm=reading["rotational_speed_rpm"],
                 initial_tool_wear_min=reading["tool_wear_min"])
        c.put("/api/client/config", json=cfg).raise_for_status()
        analysis = c.post("/api/client/analyse").json()["machine_diagnostics"][1]
        assert analysis["ai4i"]["status"] == "review" and "Inspect" in analysis["recommendation"]
        for path in ("machines", "maintenance"):
            machines = c.get("/api/factory/" + path).json()["machines"]
            assert len(machines) == 5
            assert machines[1]["ai4i"] == analysis["ai4i"]
        assert c.get("/api/simulation/status").json()["sim_time_hr"] == 0
