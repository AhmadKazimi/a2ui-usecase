"""Turns the agent's final text into WebSocket frames (A2UI v0.9, no macros).

Text outside <a2ui>…</a2ui> becomes one agentText frame. The block inside is A2UI Express
written by the LLM (RestaurantList / RestaurantCard / RestaurantDetails); the SDK validates it
against the catalog and compiles it to A2UI v0.9 JSON messages, each sent as one a2ui frame.
"""

from __future__ import annotations

import json
import logging
from pathlib import Path

from a2ui.core import Catalog
from a2ui.parser import A2uiPart, TextPart
from a2ui.processor import A2uiRequestProcessor

from app import data, protocol

log = logging.getLogger(__name__)

SORRY = "Sorry, I couldn't show that. Please try again."
CATALOG_PATH = Path(__file__).parent / "catalog" / "restaurant_catalog.json"
_CATALOG_DOC = json.loads(CATALOG_PATH.read_text())
CATALOG_ID = _CATALOG_DOC["catalogId"]
VERSION = "v0.9"

_processor = A2uiRequestProcessor(catalogs=[Catalog.from_json(_CATALOG_DOC)])
PROMPT_SNIPPET: str = _processor.prompt_snippet  # tells the LLM the Express grammar + our 3 components


def card_props(r: dict) -> dict:
    """The RestaurantCard properties for one restaurant record. Every value is a string."""
    return {
        "restaurantId": r["id"],
        "name": r["name"],
        "imageUrl": r["imageUrl"],
        "rating": str(r["rating"]),
        "cuisine": r["cuisine"],
        "address": r["address"],
        "lat": str(r["lat"]),
        "lng": str(r["lng"]),
    }


def details_props(r: dict) -> dict:
    """The RestaurantDetails properties for one restaurant record. Every value is a string."""
    return card_props(r) | {
        "priceRange": r["priceRange"],
        "phone": r["phone"],
        "hours": r["hours"],
        "description": r["description"],
        "popularDishes": ", ".join(r["popularDishes"]),
    }


def _surface(turn_id: str) -> str:
    return f"turn-{turn_id}"


def details_frames(restaurant_id: str, turn_id: str) -> list[dict]:
    """A card tap: the details surface built straight from data, no LLM. Unknown id → apology."""
    try:
        r = data.get_restaurant(restaurant_id)
    except KeyError:
        return [protocol.agent_text(SORRY)]
    surface_id = _surface(turn_id)
    root = {"id": "root", "component": "RestaurantDetails", **details_props(r)}
    return [
        protocol.a2ui({"version": VERSION, "createSurface": {"surfaceId": surface_id, "catalogId": CATALOG_ID}}),
        protocol.a2ui({"version": VERSION, "updateComponents": {"surfaceId": surface_id, "components": [root]}}),
    ]


def reply_to_frames(llm_output: str, turn_id: str) -> list[dict]:
    log.info("LLM reply (turn %s):\n%s", turn_id, llm_output)
    try:
        parts = _processor.parse_response(llm_output)
        text = " ".join(p.text.strip() for p in parts if isinstance(p, TextPart) and p.text.strip())
        frames = [protocol.agent_text(text)] if text else []
        for msg in (m for p in parts if isinstance(p, A2uiPart) for m in p.a2ui):
            wire = msg.model_dump(by_alias=True, exclude_none=True)
            body = next(v for k, v in wire.items() if k != "version")
            body["surfaceId"] = _surface(turn_id)
            for c in body.get("components", []):
                if "restaurantId" in c:
                    data.get_restaurant(c["restaurantId"])  # KeyError → the LLM invented a restaurant
            frames.append(protocol.a2ui(wire))
        return frames or [protocol.agent_text(SORRY)]  # an empty reply is not an answer
    except Exception:
        log.exception("Could not turn the agent reply into UI. Raw output:\n%s", llm_output)
        return [protocol.agent_text(SORRY)]
