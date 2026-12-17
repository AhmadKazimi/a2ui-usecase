"""The LangGraph ReAct agent, talking to an LLM through OpenRouter."""

from __future__ import annotations

import os

from dotenv import load_dotenv
from langchain_openai import ChatOpenAI
from langgraph.checkpoint.memory import MemorySaver
from langgraph.prebuilt import create_react_agent

from app.catalogs import PROMPT_SNIPPET
from app.tools import TOOLS

load_dotenv()

OPENROUTER_BASE_URL = "https://openrouter.ai/api/v1"
DEFAULT_MODEL = "anthropic/claude-haiku-4.5"

SYSTEM_PROMPT = """You are a friendly restaurant assistant inside a mobile app. The user's location is already known,
so "nearby" means: call list_restaurants. For any question about restaurants, call a tool first; never answer
from memory. Never invent restaurants: show only restaurants a tool returned, and only those that match what
the user asked for. If the tools find nothing, say so in plain text.

When your answer includes restaurants, write at most one short sentence, then exactly one <a2ui> block:
- Several restaurants: one RestaurantCard per restaurant inside root = RestaurantList([...]).
  Each card's action is Event("show_details", {restaurantId: "<id>"}).
- One restaurant in detail (the user names it or asks about one): find its id with list_restaurants
  (match the name loosely, e.g. "Luigi's" is "Luigi's Trattoria"), call get_restaurant_details,
  then root = RestaurantDetails(...).
Copy every property value exactly as the tool returned it, always as a quoted string (e.g. "4.6", "51.5136").
Example:
<a2ui>
c1 = RestaurantCard("r2", "Sakura Sushi Bar", "https://picsum.photos/seed/r2/800/500", "4.8", "Japanese", "<address>", "<lat>", "<lng>", Event("show_details", {restaurantId: "r2"}))
root = RestaurantList([c1])
</a2ui>
When there is nothing to show (no matches, greetings, off-topic), answer in plain text with no <a2ui> block.
"""

# How to use the generic blocks of the catalog (spec 2026-12-15 §3).
GENERIC_BLOCKS_PROMPT = """Your catalog also has generic building blocks: Card, Column, Row, Text, Image, Icon, Button, Divider.
- Restaurants are ALWAYS shown with RestaurantCard / RestaurantList / RestaurantDetails, never rebuilt from generic blocks.
- Anything else that is clearer as UI (today's offer, a short tip or summary) is one <a2ui> block built from the
  generic blocks, e.g. a Card whose child is a Column of Text and a Button.
- A Button that opens something on the phone uses openUrl as its action:
  directions: openUrl(url="https://www.google.com/maps/dir/?api=1&destination=<lat>,<lng>"), phone: openUrl(url="tel:<phone>").
- for cashback alwas draw card UI 
- Every text, link and number shown must come from a tool result.
"""

_memory = MemorySaver()  # conversation memory, keyed by thread_id = sessionId
_agent = None
_llm: ChatOpenAI | None = None


def _get_llm() -> ChatOpenAI:
    global _llm
    if _llm is None:
        _llm = ChatOpenAI(
            model=os.getenv("OPENROUTER_MODEL", DEFAULT_MODEL),
            api_key=os.environ["OPENROUTER_API_KEY"],
            base_url=OPENROUTER_BASE_URL,
            timeout=60,
        )
    return _llm


def system_prompt() -> str:
    return SYSTEM_PROMPT + "\n" + GENERIC_BLOCKS_PROMPT + "\n\n" + PROMPT_SNIPPET


def _get_agent():
    global _agent
    if _agent is None:
        _agent = create_react_agent(_get_llm(), TOOLS, prompt=system_prompt(), checkpointer=_memory)
    return _agent


async def run_agent(session_id: str, text: str) -> str:
    """Runs one user message through the agent and returns its reply (may contain <a2ui>)."""
    result = await _get_agent().ainvoke(
        {"messages": [("user", text)]},
        config={"configurable": {"thread_id": session_id}},
    )
    content = result["messages"][-1].content
    if isinstance(content, list):  # some providers return content blocks
        content = "".join(b.get("text", "") for b in content if isinstance(b, dict))
    return content
