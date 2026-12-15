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
    async def agent(sid, text, revision=None):
        return f"Here:\n<a2ui>root = RestaurantList([{_card('r1')}])</a2ui>"

    f = _turn({"type": "userMessage", "sessionId": "s", "text": "nearby"}, monkeypatch, agent)
    types = [x["type"] for x in f if x["type"] != "keepWaiting"]
    assert types[0] == "turnStart" and types[1] == "agentText" and "a2ui" in types and types[-1] == "turnCompleted"
    assert f[0]["turnId"] == f[-1]["turnId"]


def test_heartbeat_while_agent_slow(monkeypatch):
    main.HEARTBEAT_SECONDS = 0.05

    async def agent(sid, text, revision=None):
        await asyncio.sleep(0.2)
        return "hello"

    f = _turn({"type": "userMessage", "sessionId": "s", "text": "hi"}, monkeypatch, agent)
    assert any(x["type"] == "keepWaiting" for x in f)


def test_tap_skips_llm(monkeypatch):
    async def agent(sid, text, revision=None):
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
    async def agent(sid, text, revision=None):
        raise RuntimeError("openrouter down")

    f = _turn({"type": "userMessage", "sessionId": "s", "text": "hi"}, monkeypatch, agent)
    assert f[-2]["type"] == "agentText" and f[-1]["type"] == "turnCompleted"


def test_client_disconnect_mid_turn(monkeypatch):
    async def agent(sid, text, revision=None):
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


# --- Catalog revisions (spec 2026-12-15 §4) ----------------------------------------------------

from app.catalogs import REV1, REV2  # noqa: E402


def _caps(*ids):
    return {"v0.9": {"supportedCatalogIds": list(ids)}}


def _catalog_ids(frames):
    return [f["message"]["createSurface"]["catalogId"] for f in frames if f["type"] == "a2ui" and "createSurface" in f["message"]]


def _recording_agent(seen):
    async def agent(sid, text, revision=None):
        seen.append(revision)
        return f"<a2ui>root = RestaurantList([{_card('r1')}])</a2ui>"

    return agent


def test_frame_without_capabilities_uses_rev1(monkeypatch):  # today's app
    seen = []
    f = _turn({"type": "userMessage", "sessionId": "s", "text": "nearby"}, monkeypatch, _recording_agent(seen))
    assert seen == [REV1] and _catalog_ids(f) == [REV1.id]


def test_frame_advertising_rev2_uses_rev2(monkeypatch):
    seen = []
    frame = {"type": "userMessage", "sessionId": "s", "text": "nearby", "a2uiClientCapabilities": _caps(REV2.id)}
    f = _turn(frame, monkeypatch, _recording_agent(seen))
    assert seen == [REV2] and _catalog_ids(f) == [REV2.id]


def test_app_supporting_none_of_our_catalogs_gets_text_only(monkeypatch):
    async def agent(sid, text, revision=None):
        return f"Here:\n<a2ui>root = RestaurantList([{_card('r1')}])</a2ui>"

    frame = {"type": "userMessage", "sessionId": "s", "text": "nearby", "a2uiClientCapabilities": _caps("https://other/c.json")}
    f = _turn(frame, monkeypatch, agent)
    assert [x["type"] for x in f if x["type"] != "keepWaiting"] == ["turnStart", "agentText", "turnCompleted"]


def test_tap_renders_details_under_the_apps_revision():
    frame = {
        "type": "userAction", "sessionId": "s",
        "action": {"name": "show_details", "surfaceId": "turn-x", "sourceComponentId": "c1",
                   "timestamp": "2026-12-15T10:00:00Z", "context": {"restaurantId": "r3"}},
        "a2uiClientCapabilities": _caps(REV2.id),
    }
    f = _turn(frame)
    assert _catalog_ids(f) == [REV2.id]
    comps = [c for x in f if x["type"] == "a2ui" for c in x["message"].get("updateComponents", {}).get("components", [])]
    assert comps[0]["component"] == "RestaurantDetails" and comps[0]["restaurantId"] == "r3"
