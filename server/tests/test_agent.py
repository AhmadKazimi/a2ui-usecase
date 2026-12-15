"""The system prompt: restaurant rules + generic-blocks rules + the catalog's prompt snippet."""

from app.agent import GENERIC_BLOCKS_PROMPT, SYSTEM_PROMPT, system_prompt
from app.catalogs import PROMPT_SNIPPET


def test_prompt_has_all_three_parts():
    p = system_prompt()
    assert SYSTEM_PROMPT in p and GENERIC_BLOCKS_PROMPT in p and PROMPT_SNIPPET in p
