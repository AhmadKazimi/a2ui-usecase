"""FastAPI app: one WebSocket connection per turn.

App → server: exactly one frame, userMessage or userAction.
Server → app: turnStart, keepWaiting every 2 s, agentText / a2ui frames, turnCompleted, then close.
"""

from __future__ import annotations

import asyncio
import contextlib
import json
import logging
import uuid

from fastapi import FastAPI, WebSocket, WebSocketDisconnect

from app import protocol, ui
from app.agent import run_agent

log = logging.getLogger(__name__)

HEARTBEAT_SECONDS = 2
AGENT_TIMEOUT_SECONDS = 60
NOT_UNDERSTOOD = "I didn't understand that request."

app = FastAPI(title="A2UI restaurant agent")


async def _build_frames(raw: str, turn_id: str) -> list[dict]:
    """Validates the app's frame and produces the content frames for this turn."""
    try:
        frame = json.loads(raw)
        session_id = frame["sessionId"]
        kind = frame["type"]
        if not isinstance(session_id, str) or not session_id:
            raise ValueError("sessionId")
        if kind == "userMessage":
            text = frame["text"]
            if not isinstance(text, str) or not text.strip():
                raise ValueError("text")
        elif kind == "userAction":
            action = frame["action"]
            restaurant_id = action["context"]["restaurantId"]
            if action["name"] != "show_details" or not isinstance(restaurant_id, str):
                raise ValueError("action")
        else:
            raise ValueError("type")
    except (ValueError, KeyError, TypeError):  # json.JSONDecodeError is a ValueError
        return [protocol.agent_text(NOT_UNDERSTOOD)]

    try:
        if kind == "userMessage":
            reply = await asyncio.wait_for(run_agent(session_id, text), AGENT_TIMEOUT_SECONDS)
        else:
            # A tap skips the LLM: render the details macro directly, same pipeline.
            reply = f'<a2ui>root = RestaurantDetailsCard({json.dumps(restaurant_id)})</a2ui>'
        return ui.get_ui_session(session_id).reply_to_frames(reply, turn_id)
    except Exception:
        log.exception("Turn %s failed", turn_id)
        return [protocol.agent_text(ui.SORRY)]


async def _heartbeat(ws: WebSocket) -> None:
    with contextlib.suppress(Exception):
        while True:
            await asyncio.sleep(HEARTBEAT_SECONDS)
            await ws.send_json(protocol.keep_waiting())


@app.websocket("/ws")
async def turn(ws: WebSocket) -> None:
    await ws.accept()
    try:
        first = await ws.receive()
        if first["type"] == "websocket.disconnect":
            return
        raw = first.get("text") or ""  # a binary frame falls through to NOT_UNDERSTOOD
        turn_id = uuid.uuid4().hex
        await ws.send_json(protocol.turn_start(turn_id))

        work = asyncio.create_task(_build_frames(raw, turn_id))
        heartbeat = asyncio.create_task(_heartbeat(ws))
        listener = asyncio.create_task(ws.receive())  # watches for the app hanging up
        try:
            while not work.done():
                await asyncio.wait({work, listener}, return_when=asyncio.FIRST_COMPLETED)
                if listener.done() and not work.done():
                    hung_up = listener.exception() is not None or listener.result()["type"] == "websocket.disconnect"
                    if hung_up:
                        work.cancel()
                        log.info("App disconnected mid-turn %s; turn cancelled", turn_id)
                        return
                    listener = asyncio.create_task(ws.receive())  # stray frame: ignore it
        finally:
            heartbeat.cancel()

        for frame in work.result():
            await ws.send_json(frame)
        await ws.send_json(protocol.turn_completed(turn_id))
        listener.cancel()
        await ws.close()
    except WebSocketDisconnect:
        log.info("App disconnected")
