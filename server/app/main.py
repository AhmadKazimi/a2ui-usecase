"""FastAPI app: one WebSocket connection per turn.

App → server: exactly one frame, userMessage or userAction.
Server → app: turnStart, keepWaiting every 2 s, agentText / a2ui frames, turnCompleted, then close.
"""

from __future__ import annotations

import asyncio
import contextlib
import json
import logging
import os
import uuid

from fastapi import FastAPI, WebSocket, WebSocketDisconnect

from app import catalogs, protocol, ui
from app.agent import run_agent

# uvicorn only configures its own loggers; this makes the app's logs visible too.
# LOG_LEVEL=DEBUG also shows every keepWaiting heartbeat.
logging.basicConfig(
    level=os.getenv("LOG_LEVEL", "INFO").upper(),
    format="%(asctime)s %(levelname)s %(name)s: %(message)s",
    datefmt="%H:%M:%S",
)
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

    # One catalog for every app (spec 2026-12-15 §4); a frame that doesn't list it still gets it.
    if not catalogs.app_lists_catalog(frame.get("a2uiClientCapabilities")):
        log.info("Frame does not list catalog %s: %r", catalogs.CATALOG_ID, frame.get("a2uiClientCapabilities"))
    try:
        if kind == "userMessage":
            reply = await asyncio.wait_for(run_agent(session_id, text), AGENT_TIMEOUT_SECONDS)
            return ui.reply_to_frames(reply, turn_id)
        # A tap skips the LLM: the details surface is built straight from the data.
        return ui.details_frames(restaurant_id, turn_id)
    except Exception:
        log.exception("Turn %s failed", turn_id)
        return [protocol.agent_text(ui.SORRY)]


def _pretty(frame: dict | str) -> str:
    """Indented JSON for the logs; a text frame that isn't JSON is logged as is."""
    if isinstance(frame, str):
        try:
            frame = json.loads(frame)
        except ValueError:
            return frame
    return json.dumps(frame, ensure_ascii=False, indent=2)


async def _send(ws: WebSocket, frame: dict) -> None:
    """Sends one frame to the app and logs it (heartbeats only at DEBUG)."""
    level = logging.DEBUG if frame["type"] == "keepWaiting" else logging.INFO
    log.log(level, "→ app  %s", _pretty(frame))
    await ws.send_json(frame)


async def _heartbeat(ws: WebSocket) -> None:
    with contextlib.suppress(Exception):
        while True:
            await asyncio.sleep(HEARTBEAT_SECONDS)
            await _send(ws, protocol.keep_waiting())


@app.websocket("/ws")
async def turn(ws: WebSocket) -> None:
    await ws.accept()
    try:
        first = await ws.receive()
        if first["type"] == "websocket.disconnect":
            return
        raw = first.get("text") or ""  # a binary frame falls through to NOT_UNDERSTOOD
        log.info("← app  %s", _pretty(raw) if raw else f"<{len(first.get('bytes') or b'')} binary bytes>")
        turn_id = uuid.uuid4().hex
        await _send(ws, protocol.turn_start(turn_id))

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
                    log.info("← app  (ignored, mid-turn) %s", listener.result().get("text"))
                    listener = asyncio.create_task(ws.receive())  # stray frame: ignore it
        finally:
            heartbeat.cancel()

        for frame in work.result():
            await _send(ws, frame)
        await _send(ws, protocol.turn_completed(turn_id))
        listener.cancel()
        await ws.close()
    except WebSocketDisconnect:
        log.info("App disconnected")
