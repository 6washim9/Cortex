import json
import time

from fastapi.testclient import TestClient

from aos.daemon.app import create_app


def _wait_for_status(client, session_id, wanted, timeout=10.0):
    deadline = time.time() + timeout
    while time.time() < deadline:
        resp = client.get(f"/api/sessions/{session_id}")
        assert resp.status_code == 200
        if resp.json()["session"]["status"] == wanted:
            return resp.json()
        time.sleep(0.05)
    raise AssertionError(f"session did not reach status {wanted!r}")


def test_health(ctx):
    with TestClient(create_app(ctx)) as client:
        resp = client.get("/api/health")
        assert resp.status_code == 200
        body = resp.json()
        assert body["status"] == "ok"
        assert body["offline"] is True
        assert "mock" in body["providers"]


def test_tools_list_with_policies(ctx):
    with TestClient(create_app(ctx)) as client:
        body = client.get("/api/tools").json()
        names = {t["function"]["name"] for t in body["tools"]}
        assert names == {"fs_list", "fs_read", "fs_write"}
        assert body["permissions"]["fs_write"] == "ask"


def test_quick_answer_does_not_escalate(ctx):
    with TestClient(create_app(ctx)) as client:
        resp = client.post("/api/chat", json={"message": "hello"})
        assert resp.status_code == 200
        body = resp.json()
        assert body["escalated"] is False
        assert body["answer"]


def test_escalation_starts_a_session(ctx):
    with TestClient(create_app(ctx)) as client:
        resp = client.post("/api/chat", json={"message": "Create a file called report.txt with a summary"})
        assert resp.status_code == 200
        body = resp.json()
        assert body["escalated"] is True
        sid = body["session_id"]
        info = _wait_for_status(client, sid, "awaiting_approval")
        assert info["approvals"], "write must surface a pending approval"


def test_full_session_with_approval_flow(ctx):
    with TestClient(create_app(ctx)) as client:
        resp = client.post("/api/sessions", json={"task": "Create a file called report.txt with a summary"})
        sid = resp.json()["session_id"]
        info = _wait_for_status(client, sid, "awaiting_approval")
        approval_id = info["approvals"][0]["id"]

        denied = client.post(f"/api/approvals/{approval_id}", json={"action": "deny"})
        assert denied.status_code == 200

        resp2 = client.post("/api/sessions", json={"task": "Create a file called report.txt with a summary"})
        sid2 = resp2.json()["session_id"]
        info2 = _wait_for_status(client, sid2, "awaiting_approval")
        approval_id2 = info2["approvals"][0]["id"]

        approved = client.post(f"/api/approvals/{approval_id2}", json={"action": "approve"})
        assert approved.status_code == 200
        done = _wait_for_status(client, sid2, "completed")
        assert done["messages"], "completed session should have an assistant message"


def test_approval_twice_is_conflict(ctx):
    with TestClient(create_app(ctx)) as client:
        resp = client.post("/api/sessions", json={"task": "Create a file called report.txt"})
        sid = resp.json()["session_id"]
        info = _wait_for_status(client, sid, "awaiting_approval")
        approval_id = info["approvals"][0]["id"]
        client.post(f"/api/approvals/{approval_id}", json={"action": "approve"})
        again = client.post(f"/api/approvals/{approval_id}", json={"action": "approve"})
        assert again.status_code == 409


def test_plugins_endpoint(ctx):
    with TestClient(create_app(ctx)) as client:
        body = client.get("/api/plugins").json()
        assert body["plugins"]
        builtins = body["plugins"][0]
        assert builtins["name"] == "builtins"
        assert set(builtins["tools"]) == {"fs_list", "fs_read", "fs_write"}
        assert set(builtins["context_providers"]) == {"time", "workspace", "memory"}
        assert builtins["evaluators"] == ["fact-extractor"]


def test_facts_flow_through_api(ctx):
    with TestClient(create_app(ctx)) as client:
        resp = client.post("/api/sessions", json={"task": "Create a file called report.txt with a summary"})
        sid = resp.json()["session_id"]
        info = _wait_for_status(client, sid, "awaiting_approval")
        approval_id = info["approvals"][0]["id"]
        client.post(f"/api/approvals/{approval_id}", json={"action": "approve"})
        done = _wait_for_status(client, sid, "completed")
        assert any(f["predicate"] == "wrote_file" for f in done["facts"])
        assert client.get("/api/facts").json()["facts"]


def test_ws_replays_state_for_late_subscriber(ctx):
    with TestClient(create_app(ctx)) as client:
        resp = client.post("/api/sessions", json={"task": "Create a file called report.txt with a summary"})
        sid = resp.json()["session_id"]
        _wait_for_status(client, sid, "awaiting_approval")
        with client.websocket_connect(f"/ws/sessions/{sid}") as ws:
            replay = json.loads(ws.receive_text())
            assert replay["type"] == "session.replay"
            assert replay["data"]["status"] == "awaiting_approval"
            assert replay["data"]["approvals"]
            assert replay["data"]["events"]


def test_unknown_session_404(ctx):
    with TestClient(create_app(ctx)) as client:
        assert client.get("/api/sessions/nope").status_code == 404
        assert client.post("/api/approvals/nope", json={"action": "approve"}).status_code == 404
