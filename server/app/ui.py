"""Turns the agent's final text into WebSocket frames.

Text outside <a2ui>…</a2ui> becomes one agentText frame. The block inside is parsed
(Express format), its macros are expanded into restaurant components, and each
resulting A2UI v1.0 message becomes an a2ui frame.
"""

from __future__ import annotations

import json
import logging
from pathlib import Path

from a2ui.core import Catalog
from a2ui.parser import A2uiPart, TextPart
from a2ui.processor import A2uiRequestProcessor
from a2ui.transformers.macros import MacroExpander

from app import protocol
from app.macros import MACROS

log = logging.getLogger(__name__)

SORRY = "Sorry, I couldn't show that. Please try again."
CATALOG_PATH = Path(__file__).parent / "catalog" / "restaurant_catalog.json"
_CATALOG_DOC = json.loads(CATALOG_PATH.read_text())
CATALOG_ID = _CATALOG_DOC["catalogId"]


class UiSession:
    """One per app session: the macro expander tracks surfaces across turns."""

    def __init__(self) -> None:
        catalog = Catalog.from_json(_CATALOG_DOC)
        # catalog_id = the restaurant catalog: macros are added to it in place.
        # passthrough_components=[]: the LLM only sees the two macros, never raw components.
        self.expander = MacroExpander(
            MACROS, catalog_id=CATALOG_ID, passthrough_components=[], on_error="raise"
        )
        self.processor = A2uiRequestProcessor(catalogs=self.expander.transform_catalogs([catalog]))
        self.prompt_snippet: str = self.processor.prompt_snippet

    def reply_to_frames(self, llm_output: str, turn_id: str) -> list[dict]:
        try:
            parts = self.processor.parse_response(llm_output)
            text = " ".join(p.text.strip() for p in parts if isinstance(p, TextPart) and p.text.strip())
            inference = [m for p in parts if isinstance(p, A2uiPart) for m in p.a2ui]
            frames = [protocol.agent_text(text)] if text else []
            if inference:
                for msg in self.expander.transform_to_transport(inference):
                    wire = msg.model_dump(by_alias=True, exclude_none=True)
                    body = next(v for k, v in wire.items() if k != "version")
                    body["surfaceId"] = f"turn-{turn_id}"
                    frames.append(protocol.a2ui(wire))
            return frames or [protocol.agent_text(SORRY)]  # an empty reply is not an answer
        except Exception:
            log.exception("Could not turn the agent reply into UI. Raw output:\n%s", llm_output)
            return [protocol.agent_text(SORRY)]


_sessions: dict[str, UiSession] = {}


def get_ui_session(session_id: str) -> UiSession:
    if session_id not in _sessions:
        _sessions[session_id] = UiSession()
    return _sessions[session_id]
