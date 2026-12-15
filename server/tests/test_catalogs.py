"""Catalog revisions and how an app's capabilities pick one (spec 2026-12-15 §3–§4)."""

from app.catalogs import (
    GENERIC_COMPONENTS,
    NATIVE_COMPONENTS,
    REV1,
    REV1_ID,
    REV2,
    REV2_ID,
    pick_revision,
)


def _caps(*ids):
    return {"v0.9": {"supportedCatalogIds": list(ids)}}


def test_rev1_is_native_only():
    assert REV1.id == REV1_ID
    assert sorted(REV1.catalog.components) == sorted(NATIVE_COMPONENTS)
    assert not REV1.has_generic_blocks


def test_rev2_is_generic_plus_native_plus_open_url():
    assert REV2.id == REV2_ID
    assert sorted(REV2.catalog.components) == sorted(GENERIC_COMPONENTS + NATIVE_COMPONENTS)
    assert REV2.has_generic_blocks
    assert REV2.catalog.get_function("openUrl") is not None


def test_rev2_native_components_are_rev1s():
    for name in NATIVE_COMPONENTS:
        assert REV2.catalog.resolved_component_schema(name) == REV1.catalog.resolved_component_schema(name)


def test_no_capabilities_is_rev1():  # today's app build
    assert pick_revision(None) is REV1


def test_rev2_advertised():
    assert pick_revision(_caps(REV2_ID)) is REV2


def test_rev1_advertised():
    assert pick_revision(_caps(REV1_ID)) is REV1


def test_first_supported_id_wins():
    assert pick_revision(_caps("https://other/catalog.json", REV2_ID, REV1_ID)) is REV2


def test_nothing_supported_is_none():
    assert pick_revision(_caps("https://other/catalog.json")) is None


def test_malformed_capabilities_fall_back_to_rev1():
    for bad in ("nope", {}, {"v0.9": {}}, {"v0.9": {"supportedCatalogIds": "x"}}, {"v0.9": {"supportedCatalogIds": [1]}}):
        assert pick_revision(bad) is REV1, bad
