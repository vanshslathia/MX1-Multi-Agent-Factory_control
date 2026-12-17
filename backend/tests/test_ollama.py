"""Deterministic tests. The optional Playwright workflow uses the actual local GPU."""
import json
from zipfile import ZipFile

import pytest
from fastapi.testclient import TestClient

from app.agents.claude_adapter import ClaudeAdapter
from app.evaluation.archive import archive_evaluation
from app.main import app
from app.services import ollama


def reply(content):
    return {"model": "qwen3:4b", "done": True, "done_reason": "stop",
            "message": {"role": "assistant", "content": content}}


@pytest.fixture
def local(monkeypatch):
    requests = []

    def respond(route, body=None):
        if route == "tags":
            return {"models": [{"name": "qwen3:4b", "digest": "local-digest", "details": {"family": "qwen3"}}]}
        assert route == "chat" and not body["stream"] and not body["think"]
        assert body["model"] == "qwen3:4b"
        assert len(body["format"]["required"]) <= 5
        requests.append(body)
        coordinator = "Coordinator Agent" in body["messages"][0]["content"]
        vote = "protect" if coordinator else "propose"
        return reply(json.dumps({k: vote for k in body["format"]["required"]}))

    monkeypatch.setattr(ollama, "_request", respond)
    monkeypatch.setattr(ClaudeAdapter, "call_with_tool", lambda *_: pytest.fail("Unexpected cloud request"))
    return requests


@pytest.fixture
def client():
    with TestClient(app) as c:
        login = c.post("/api/auth/login", json={"email": "operator@mx1-factory.local", "password": "MX1Control!2026"})
        c.headers["Authorization"] = "Bearer " + login.json()["access_token"]
        c.post("/api/client/preset/full_synthetic_demo").raise_for_status()
        yield c
        c.post("/api/simulation/reset?mode=ai_multi_agent&seed=42").raise_for_status()


@pytest.mark.parametrize("bad", ['{}', '{"0":"propose","0":"defer"}', '{"0":"execute_anything"}',
                                 '{"0":"propose","1":"propose"}', '[]', 'garbage'])
def test_bad_or_ambiguous_vote_fails_closed(local, monkeypatch, bad):
    q = ollama.Qwen()
    monkeypatch.setattr(ollama, "_request", lambda *_: reply(bad))
    with pytest.raises(ollama.OllamaError):
        q.choose("Materials Agent", [{}])
    assert not q.calls


def test_no_credentials_proxy_or_redirect(monkeypatch):
    import httpx
    ctor = httpx.Client

    def request(req):
        assert str(req.url) == "http://127.0.0.1:11434/api/tags"
        assert "authorization" not in req.headers
        return httpx.Response(307, headers={"location": "https://example.test/"})

    def fake(**opts):
        assert opts["trust_env"] is False and opts["follow_redirects"] is False
        return ctor(**opts, transport=httpx.MockTransport(request))

    monkeypatch.setattr(httpx, "Client", fake)
    assert not ollama.status()["available"]


def test_unavailable_or_remote_model_preserves_run(client, monkeypatch):
    before = client.get("/api/simulation/status").json()["run_id"]
    for bad in ([], [{"name":"qwen3:4b", "details":{"family":"qwen3"}, "digest":"abc", "remote_host":"cloud"}]):
        monkeypatch.setattr(ollama, "_request", lambda *_: {"models": bad})
        assert not client.get("/api/simulation/ollama").json()["available"]
        assert client.post("/api/simulation/reset?mode=ollama_local").status_code == 400
        assert client.post("/api/simulation/evaluate", json={"ai_mode":"ollama_local"}).status_code == 400
        assert client.post("/api/client/run", json={"ai_mode":"ollama_local"}).status_code == 400
        assert client.get("/api/simulation/status").json()["run_id"] == before


def test_model_drives_tool_execution_and_replay(client, local, monkeypatch):
    assert client.get("/api/simulation/ollama").json()["available"]
    run = client.post("/api/simulation/reset?mode=ollama_local&seed=42").json()
    assert run["model_calls"]["Coordinator Agent"] and run["reasoning_source"] == ollama.SOURCE
    assert run["m2_job"] == "ORD-1001"
    result = client.post("/api/simulation/disrupt", json={"run_id":run["run_id"],"kind":"m2_spike"})
    result.raise_for_status()
    replay = client.get(f"/api/simulation/{run['run_id']}/replay").json()
    d = next(d for d in replay["timeline"] if (d["conflict_group"] or "").startswith("CONFLICT-M2-"))
    assert d["tradeoff"]["winner"] == "a" and d["validation_passed"]
    assert d["reasoning_source"] == ollama.SOURCE and d["factory_state_summary"]["model_digest"] == "local-digest"
    assert "Qwen3 Coordinator" in d["coordinator_reason"] and "Executed" in d["actual_outcome"]
    assert not result.json()["kpis"]["hard_constraint_violations"]
    # The next response must not cause a retry, a policy vote or a Claude call.
    monkeypatch.setattr(ollama, "_request", lambda *_: reply("{}"))
    r = client.post("/api/simulation/disrupt", json={"run_id":run["run_id"],"kind":"rush_order"})
    assert r.status_code == 400
    stopped = client.get("/api/simulation/status").json()
    assert stopped["paused"] and stopped["provider_error"]
    assert client.post("/api/simulation/resume").json()["paused"]
    assert client.post("/api/simulation/step", json={"hours":1}).status_code == 400


def test_qwen_can_overrule_candidate_and_change_winner(client, local, monkeypatch):
    run = client.post("/api/simulation/reset?mode=ollama_local&seed=42").json()
    original = ollama._request

    def choose(route, body):
        if "Coordinator Agent" in body["messages"][0]["content"]:
            return reply(json.dumps({i:"delay" for i in body["format"]["required"]}))
        return original(route, body)

    monkeypatch.setattr(ollama, "_request", choose)
    client.post("/api/simulation/disrupt", json={"run_id":run["run_id"],"kind":"m2_spike"}).raise_for_status()
    log = client.get("/api/agents/decisions").json()["decisions"]
    d = next(d for d in log if (d["conflict_group"] or "").startswith("CONFLICT-M2-"))
    assert d["decision_status"] == "rejected" and d["tradeoff"]["winner"] == "b"
    assert d["actual_outcome"] == "Proposal not executed."


def test_paired_archive_has_the_actual_provider_and_all_roles(local, tmp_path):
    report = archive_evaluation(directory=tmp_path, num_seeds=2, start_seed=42, horizon_hours=48, ai_mode=ollama.MODE)
    assert report["reasoning_source"] == ollama.SOURCE
    assert report["summary"]["hard_constraint_violations"] == 0
    with ZipFile(next(tmp_path.glob("*.zip"))) as archive:
        for row in report["paired_runs"]:
            data = json.loads(archive.read(row["ai_run_id"] + ".json"))
            assert data["run"]["mode"] == ollama.MODE
            assert len(data["timeline"]) == len(data["proposals"]) > 0
            assert all(d["reasoning_source"] == ollama.SOURCE for d in data["timeline"])
    prompts = [r["messages"][0]["content"] for r in local]
    for role in ("Maintenance", "Quality", "Scheduling", "Materials", "Coordinator"):
        assert any(role + " Agent" in p for p in prompts)


def test_demo_recording_is_authenticated_and_has_both_arms(client):
    path = "/api/simulation/ollama/example"
    sample = client.get(path).json()
    assert sample["ai_mode"] == ollama.MODE
    for arm in ("AI","RB"):
        r = client.get(f"/api/simulation/{sample['evaluation_id']}-{arm}-S42/replay").json()
        assert r["kpis"]["hard_constraint_violations"] == 0
        assert r["run"]["mode"] == (ollama.MODE if arm == "AI" else "rule_based")
        if arm == "AI":
            assert len(r["timeline"]) == len(r["proposals"]) == 159
            assert all(x["validation_passed"] for x in r["timeline"] if x["decision_status"] == "accepted")
    with TestClient(app) as anonymous:
        assert anonymous.get(path).status_code in (401,403)
        assert anonymous.get("/api/simulation/ollama").status_code in (401,403)


def test_claude_mode_still_uses_only_claude_adapter(client, monkeypatch):
    prompts = []

    def stub(self, prompt, payload, tool):
        prompts.append(prompt)
        return {"proposals": []}

    monkeypatch.setattr(ClaudeAdapter, "is_available", lambda self: True)
    monkeypatch.setattr(ClaudeAdapter, "call_with_tool", stub)
    monkeypatch.setattr(ollama, "_request", lambda *_: pytest.fail("Unexpected Ollama request"))
    r = client.post("/api/simulation/reset?mode=claude_live&seed=42")
    r.raise_for_status()
    assert r.json()["reasoning_source"] == "claude_api"
    assert len(set(prompts)) == 4


def test_initial_inference_failure_does_not_publish_partial_plant(client, local, monkeypatch):
    before = client.get("/api/simulation/status").json()["run_id"]
    original = ollama._request

    def truncate(path, payload=None):
        if path == "tags":
            return original(path)
        return {**reply('{"0":"propose"}'), "done_reason":"length"}

    monkeypatch.setattr(ollama, "_request", truncate)
    failure = client.post("/api/simulation/reset?mode=ollama_local&seed=42")
    assert failure.status_code == 400 and "invalid decision" in failure.text
    assert client.get("/api/simulation/status").json()["run_id"] == before


def test_ollama_model_cannot_supply_arbitrary_tools(local, monkeypatch):
    q = ollama.Qwen()
    msg = reply('{"0":"propose"}')
    msg["message"]["tool_calls"] = [{"function":{"name":"dispatch_order","arguments":{"order_id":"made-up"}}}]
    monkeypatch.setattr(ollama, "_request", lambda *_:msg)
    with pytest.raises(ollama.OllamaError):
        q.choose("Scheduling Agent", [{}])
