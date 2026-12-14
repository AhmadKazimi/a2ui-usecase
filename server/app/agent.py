"""The LangGraph ReAct agent, talking to an LLM through OpenRouter."""

from __future__ import annotations

import os

from dotenv import load_dotenv
from langchain_openai import ChatOpenAI
from langgraph.checkpoint.memory import MemorySaver
from langgraph.prebuilt import create_react_agent

from app.tools import TOOLS
from app.ui import get_ui_session

load_dotenv()

OPENROUTER_BASE_URL = "https://openrouter.ai/api/v1"
DEFAULT_MODEL = "anthropic/claude-haiku-4.5"

SYSTEM_PROMPT = """You are a friendly restaurant assistant inside a mobile app. The user's location is already known,
so "nearby" means: call list_restaurants. Never invent restaurants: only use ids that a tool returned
in this conversation, and only those that match what the user asked for. If a tool returns nothing, say so in plain text.
When your answer includes restaurants, write at most one short sentence, then exactly one <a2ui> block
containing a single line: root = RestaurantResults([...ids...]) for several restaurants, or
root = RestaurantDetailsCard("<id>") for one restaurant. Use only these two macros.
When there is nothing to show (no matches, greetings, off-topic), answer in plain text with no <a2ui> block.
"""

_memory = MemorySaver()  # conversation memory, keyed by thread_id = sessionId
_agents: dict = {}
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


def _get_agent(session_id: str):
    if session_id not in _agents:
        prompt = SYSTEM_PROMPT + "\n\n" + get_ui_session(session_id).prompt_snippet
        _agents[session_id] = create_react_agent(_get_llm(), TOOLS, prompt=prompt, checkpointer=_memory)
    return _agents[session_id]


async def run_agent(session_id: str, text: str) -> str:
    """Runs one user message through the agent and returns its final reply text (may contain <a2ui>)."""
    result = await _get_agent(session_id).ainvoke(
        {"messages": [("user", text)]},
        config={"configurable": {"thread_id": session_id}},
    )
    content = result["messages"][-1].content
    if isinstance(content, list):  # some providers return content blocks
        content = "".join(b.get("text", "") for b in content if isinstance(b, dict))
    return content
