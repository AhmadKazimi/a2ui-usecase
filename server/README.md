# A2UI restaurant agent — server

A LangGraph agent over 10 hardcoded restaurants. It answers over a WebSocket (one connection
per turn) with **A2UI v0.9** UI. No macros: the LLM writes the catalog components itself
(`RestaurantList`, `RestaurantCard`, `RestaurantDetails`) in A2UI Express, and the SDK validates
them and compiles them to v0.9 JSON (`createSurface` + `updateComponents`).
Design: `../docs/superpowers/specs/2026-12-14-a2ui-restaurant-agent-design.md` (written for
v1.0 + macros; the `feat/server` branch has that version).

## Setup

```bash
cd server
uv venv --python 3.12 .venv            # or: python3.12 -m venv .venv
uv pip install --python .venv/bin/python -r requirements.txt
cp .env.example .env                   # then put your OpenRouter key in .env
```

`.env` is git-ignored. **Rotate any key that was ever pasted into a chat or a ticket.**
`OPENROUTER_MODEL` can be any OpenRouter model that supports tool calling.

## Run

```bash
.venv/bin/uvicorn app.main:app --host 0.0.0.0 --port 8000
```

The Android emulator reaches it at `ws://10.0.2.2:8000/ws`; a phone on the same Wi-Fi at
`ws://<your-computer-ip>:8000/ws`.

## Try it without the app

```bash
.venv/bin/python scripts/chat_cli.py "give me restaurants nearby"
.venv/bin/python scripts/chat_cli.py --tap r3          # card tap: no LLM call
.venv/bin/python scripts/chat_cli.py "any sushi?"
.venv/bin/python scripts/chat_cli.py "what's the weather" # text only
.venv/bin/python scripts/chat_cli.py --raw "nearby"     # full A2UI JSON
.venv/bin/python scripts/chat_cli.py "any offers today?"   # generic-block card
.venv/bin/python scripts/chat_cli.py "what's my cashback?" # generic-block cashback card
```

The CLI sends the same capabilities as the app.

Each `.` is a `keepWaiting` heartbeat.

## Tests

```bash
.venv/bin/pytest -q
```

## The catalog (which UI the agent may use)

One catalog, `…/restaurant/v0_9/rev2/catalog.json` (`app/catalogs.py`, spec
`docs/superpowers/specs/2026-12-15-mixed-catalog-design.md`): the 8 generic blocks of the official
v0.9 basic catalog (Text, Image, Icon, Row, Column, Card, Button, Divider) + its functions
(`openUrl`…) + the 3 native restaurant components. New cards built from these need **no app release**.

It sets the prompt snippet, what validation accepts and `createSurface.catalogId`. The app sends
`"a2uiClientCapabilities": {"v0.9": {"supportedCatalogIds": [<this id>]}}` in every frame; a frame
without it still gets this catalog (the server logs it).

A new **native** component needs an app release: add its schema to `restaurant_catalog.json`, add it to
`NATIVE_COMPONENTS`, and ship the app that draws it. Changing the catalog id needs both sides changed together.

## Where things are

| File | What it does |
|---|---|
| `app/main.py` | `/ws` turn: turnStart → keepWaiting → content → turnCompleted → close |
| `app/agent.py` | LangGraph ReAct agent, OpenRouter via `ChatOpenAI`, memory per `sessionId` |
| `app/tools.py`, `app/data.py` | `list_restaurants`, `get_restaurant_details`, `get_todays_offer`, `get_cashback` over the 10 restaurants |
| `app/catalog/restaurant_catalog.json` | JSON schemas of the 3 native components |
| `app/catalogs.py` | **The contract** with the app: the one catalog (generic blocks + native) |
| `app/ui.py` | Parses the reply into v0.9 messages, sets `surfaceId = turn-<turnId>`, rejects invented ids; builds the details surface for a tap without the LLM |
