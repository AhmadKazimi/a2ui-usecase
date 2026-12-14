"""Builders for the JSON frames sent over the per-turn WebSocket."""


def turn_start(turn_id: str) -> dict:
    return {"type": "turnStart", "turnId": turn_id}


def keep_waiting() -> dict:
    return {"type": "keepWaiting"}


def agent_text(text: str) -> dict:
    return {"type": "agentText", "text": text}


def a2ui(message: dict) -> dict:
    return {"type": "a2ui", "message": message}


def turn_completed(turn_id: str) -> dict:
    return {"type": "turnCompleted", "turnId": turn_id}
