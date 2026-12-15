"""The one UI catalog the agent may use (spec 2026-12-15 §3).

The 8 generic building blocks of the official A2UI v0.9 basic catalog + all its functions
(openUrl…) + the 3 native restaurant components, under one id, so a card can mix both kinds.
The Android app registers the same id (RESTAURANT_CATALOG_ID) and draws every surface with it.

The processor holds the prompt snippet the LLM sees and validates every reply against this catalog.
"""

from __future__ import annotations

import json
import logging
from pathlib import Path
from typing import Any

from a2ui.core import Catalog
from a2ui.core.basic_catalog.v0_9 import BasicCatalog
from a2ui.processor import A2uiRequestProcessor

log = logging.getLogger(__name__)

# Must equal the Android app's RESTAURANT_CATALOG_ID exactly.
CATALOG_ID = "https://example.com/catalogs/restaurant/v0_9/rev2/catalog.json"

# Must match the Android app's GENERIC_COMPONENT_NAMES and native components exactly.
GENERIC_COMPONENTS = ["Text", "Image", "Icon", "Row", "Column", "Card", "Button", "Divider"]
NATIVE_COMPONENTS = ["RestaurantList", "RestaurantCard", "RestaurantDetails"]

# The JSON schemas of the native components. Only their component entries are used.
NATIVE_SCHEMAS_PATH = Path(__file__).parent / "catalog" / "restaurant_catalog.json"


def _native_components() -> list:
    natives = Catalog.from_json(json.loads(NATIVE_SCHEMAS_PATH.read_text()))
    return [natives.get_component(n) for n in NATIVE_COMPONENTS]


CATALOG = BasicCatalog().derive(catalog_id=CATALOG_ID, components=[*GENERIC_COMPONENTS, *_native_components()])
PROCESSOR = A2uiRequestProcessor(catalogs=[CATALOG])
PROMPT_SNIPPET: str = PROCESSOR.prompt_snippet  # the Express grammar + every component and function signature


def app_lists_catalog(capabilities: Any) -> bool:
    """Whether an app frame's `a2uiClientCapabilities` lists our catalog.

    The server answers with this catalog either way; False only means the app sent nothing or
    something else, which is worth a log line when the app and server ids drift apart.
    """
    try:
        return CATALOG_ID in capabilities["v0.9"]["supportedCatalogIds"]
    except (KeyError, TypeError):
        return False
