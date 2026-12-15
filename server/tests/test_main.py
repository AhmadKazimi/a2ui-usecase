import asyncio
import json

import pytest
from fastapi.testclient import TestClient

import app.main as main
from tests.test_ui import _card


@pytest.fixture(autouse=True)
def _reset_heartbeat():
    yield
    main.HEARTBEAT_SECONDS = 2


def _turn(frame, monkeypatch=None, agent=None):
    if agent:
        monkeypatch.setattr(main, "run_agent", agent)
    with TestClient(main.app).websocket_connect("/ws") as ws:
        ws.send_text(frame if isinstance(frame, str) else json.dumps(frame))
        frames = []
        while True:
            f = ws.receive_json()
            frames.append(f)
            if f["type"] == "turnCompleted":
                break
    return frames


def test_text_turn_order(monkeypatch):
    async def agent(sid, text):
        return f"Here:\n<a2ui>root = RestaurantList([{_card('r1')}])</a2ui>"

    f = _turn({"type": "userMessage", "sessionId": "s", "text": "nearby"}, monkeypatch, agent)
    types = [x["type"] for x in f if x["type"] != "keepWaiting"]
    assert types[0] == "turnStart" and types[1] == "agentText" and "a2ui" in types and types[-1] == "turnCompleted"
    assert f[0]["turnId"] == f[-1]["turnId"]


def test_heartbeat_while_agent_slow(monkeypatch):
    main.HEARTBEAT_SECONDS = 0.05

    async def agent(sid, text):
        await asyncio.sleep(0.2)
        return "hello"

    f = _turn({"type": "userMessage", "sessionId": "s", "text": "hi"}, monkeypatch, agent)
    assert any(x["type"] == "keepWaiting" for x in f)


def test_tap_skips_llm(monkeypatch):
    async def agent(sid, text):
        raise AssertionError("LLM must not be called")

    action = {"name": "show_details", "surfaceId": "turn-a", "sourceComponentId": "c",
              "timestamp": "2026-12-14T10:00:00Z", "context": {"restaurantId": "r3"}}
    f = _turn({"type": "userAction", "sessionId": "s", "action": action}, monkeypatch, agent)
    msgs = [x["message"] for x in f if x["type"] == "a2ui"]
    comps = [c for m in msgs for c in m.get("updateComponents", {}).get("components", [])]
    assert [c["name"] for c in comps if c["component"] == "RestaurantDetails"] == ["The Burger Yard"]


def test_garbage_frame():
    f = _turn("not json")
    assert {"type": "agentText", "text": main.NOT_UNDERSTOOD} in f and f[-1]["type"] == "turnCompleted"


def test_unknown_action():
    f = _turn({"type": "userAction", "sessionId": "s", "action": {"name": "dance", "context": {}}})
    assert {"type": "agentText", "text": main.NOT_UNDERSTOOD} in f


def test_agent_error_still_completes(monkeypatch):
    async def agent(sid, text):
        raise RuntimeError("openrouter down")

    f = _turn({"type": "userMessage", "sessionId": "s", "text": "hi"}, monkeypatch, agent)
    assert f[-2]["type"] == "agentText" and f[-1]["type"] == "turnCompleted"


def test_client_disconnect_mid_turn(monkeypatch):
    async def agent(sid, text):
        await asyncio.sleep(1)
        return "late"

    monkeypatch.setattr(main, "run_agent", agent)
    with TestClient(main.app).websocket_connect("/ws") as ws:
        ws.send_json({"type": "userMessage", "sessionId": "s", "text": "hi"})
        assert ws.receive_json()["type"] == "turnStart"
    # leaving the block disconnects; the test passes if no exception propagates


def test_binary_first_frame_is_not_understood():
    with TestClient(main.app).websocket_connect("/ws") as ws:
        ws.send_bytes(b"\x00\x01")
        frames = [ws.receive_json() for _ in range(3)]
    assert [f["type"] for f in frames] == ["turnStart", "agentText", "turnCompleted"]
    assert frames[1]["text"] == main.NOT_UNDERSTOOD
