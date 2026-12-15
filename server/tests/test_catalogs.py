"""The one catalog: generic blocks + native components, and the capabilities check (spec 2026-12-15 §3–§4)."""

import json

from a2ui.core import Catalog

from app.catalogs import (
    CATALOG,
    CATALOG_ID,
    GENERIC_COMPONENTS,
    NATIVE_COMPONENTS,
    NATIVE_SCHEMAS_PATH,
    PROMPT_SNIPPET,
    app_lists_catalog,
)


def _caps(*ids):
    return {"v0.9": {"supportedCatalogIds": list(ids)}}


def test_catalog_is_generic_plus_native():
    assert CATALOG.catalog_id == CATALOG_ID
    assert sorted(CATALOG.components) == sorted(GENERIC_COMPONENTS + NATIVE_COMPONENTS)
    assert CATALOG.get_function("openUrl") is not None


def test_native_components_keep_their_json_schemas():
    natives = Catalog.from_json(json.loads(NATIVE_SCHEMAS_PATH.read_text()))
    for name in NATIVE_COMPONENTS:
        assert CATALOG.resolved_component_schema(name) == natives.resolved_component_schema(name)


def test_prompt_snippet_teaches_generic_and_native():
    assert "Button(" in PROMPT_SNIPPET and "RestaurantCard(" in PROMPT_SNIPPET


def test_app_listing_the_catalog():
    assert app_lists_catalog(_caps(CATALOG_ID))
    assert app_lists_catalog(_caps("https://other/catalog.json", CATALOG_ID))


def test_missing_other_or_malformed_capabilities():
    for caps in (None, {}, {"v0.9": {}}, "x", _caps("https://other/catalog.json")):
        assert not app_lists_catalog(caps), caps
