"""The catalog revisions the server can serve, and which one each app gets (spec 2026-12-15 §3–§4).

rev 1: the 3 native restaurant components (restaurant_catalog.json). For apps that send no
       capabilities (today's build). Remove one app release after rev 2 ships.
rev 2: the 8 generic building blocks of the official A2UI v0.9 basic catalog + all its functions
       (openUrl…) + the same 3 native components. One catalog, so a card can mix both kinds.

Each revision has its own request processor: the prompt snippet the LLM sees and the validation
of its reply only ever cover what that app can draw.
"""

from __future__ import annotations

import json
import logging
from dataclasses import dataclass
from pathlib import Path
from typing import Any

from a2ui.core import Catalog
from a2ui.core.basic_catalog.v0_9 import BasicCatalog
from a2ui.processor import A2uiRequestProcessor

log = logging.getLogger(__name__)

REV1_ID = "https://example.com/catalogs/restaurant/v0_9/catalog.json"
REV2_ID = "https://example.com/catalogs/restaurant/v0_9/rev2/catalog.json"

# Must match the Android app's GENERIC_COMPONENT_NAMES and native components exactly.
GENERIC_COMPONENTS = ["Text", "Image", "Icon", "Row", "Column", "Card", "Button", "Divider"]
NATIVE_COMPONENTS = ["RestaurantList", "RestaurantCard", "RestaurantDetails"]

CATALOG_PATH = Path(__file__).parent / "catalog" / "restaurant_catalog.json"


@dataclass(frozen=True)
class Revision:
    id: str
    catalog: Any  # a2ui Catalog
    processor: A2uiRequestProcessor

    @property
    def prompt_snippet(self) -> str:
        return self.processor.prompt_snippet

    @property
    def has_generic_blocks(self) -> bool:
        return all(self.catalog.get_component(n) is not None for n in GENERIC_COMPONENTS)


def _rev1_catalog():
    return Catalog.from_json(json.loads(CATALOG_PATH.read_text()))


def _rev2_catalog(rev1):
    """The official basic catalog's generic blocks, plus rev 1's native components, under the rev 2 id."""
    natives = [rev1.get_component(n) for n in NATIVE_COMPONENTS]
    return BasicCatalog().derive(catalog_id=REV2_ID, components=[*GENERIC_COMPONENTS, *natives])


def _revision(catalog) -> Revision:
    return Revision(id=catalog.catalog_id, catalog=catalog, processor=A2uiRequestProcessor(catalogs=[catalog]))


_rev1 = _rev1_catalog()
REV1 = _revision(_rev1)
REV2 = _revision(_rev2_catalog(_rev1))

# The app lists ids in its order of preference; this is only the lookup table.
REVISIONS: dict[str, Revision] = {REV2.id: REV2, REV1.id: REV1}


def pick_revision(capabilities: Any) -> Revision | None:
    """The revision for one app frame's `a2uiClientCapabilities`.

    Missing (today's app) or malformed → rev 1, so old apps keep working.
    The first id in `v0.9.supportedCatalogIds` the server holds wins.
    None → the app can draw none of our catalogs: answer with text only.
    """
    if capabilities is None:
        return REV1
    try:
        ids = capabilities["v0.9"]["supportedCatalogIds"]
        if not isinstance(ids, list) or not all(isinstance(i, str) for i in ids):
            raise TypeError("supportedCatalogIds")
    except (KeyError, TypeError) as e:
        log.warning("Malformed a2uiClientCapabilities (%s): %r; using rev 1", e, capabilities)
        return REV1
    for catalog_id in ids:
        if catalog_id in REVISIONS:
            return REVISIONS[catalog_id]
    log.info("App supports none of our catalogs: %s", ids)
    return None
