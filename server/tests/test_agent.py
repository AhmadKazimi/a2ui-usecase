"""The system prompt per catalog revision (spec 2026-12-15 §3)."""

from app.agent import GENERIC_BLOCKS_PROMPT, system_prompt
from app.catalogs import REV1, REV2


def test_rev1_prompt_has_no_generic_blocks():
    p = system_prompt(REV1)
    assert GENERIC_BLOCKS_PROMPT not in p and REV1.prompt_snippet in p


def test_rev2_prompt_teaches_generic_blocks_and_keeps_native_rule():
    p = system_prompt(REV2)
    assert GENERIC_BLOCKS_PROMPT in p and REV2.prompt_snippet in p
    assert "RestaurantList([...])" in p  # restaurants still use the native components
