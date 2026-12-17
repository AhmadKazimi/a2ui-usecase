# A2UI Restaurant Agent — Implementation Guide

For AI engineers building an agent that answers a mobile app with **native UI** instead of only text,
in the restaurant / food domain. It explains how this project implements the A2UI protocol, why each
design decision was made, and how to extend it.

Your coding agent has the same knowledge as a project skill: `.claude/skills/a2ui-restaurant-agent/`
(Claude Code picks it up automatically in this repo). The skill files hold the exact JSON and code;
this guide links to them instead of repeating them.

---

## 1. What this is

A user types "any sushi nearby?" in the app. An LLM agent calls tools over the restaurant data and
answers with a short sentence plus a list of **restaurant cards** that the Android app draws with its
own Compose components. Tapping a card opens a details screen. Offers and cashback appear as cards
built from generic blocks (Card, Text, Button…) the app already knows, so new cards ship without an
app release.

**A2UI** (Agent-to-UI) is the protocol for this: the agent sends a declarative component tree
(`createSurface`, `updateComponents`) referencing components from a **catalog** both sides agree on.
The app never runs agent code; it only draws components it has registered.

| | |
|---|---|
| Protocol | A2UI **v0.9** (the `androidx.a2ui.compose` library accepts only v0.9) |
| Server | Python 3.12, FastAPI WebSocket, LangGraph ReAct agent, OpenRouter (any tool-calling model), `a2ui` SDK |
| Client | Android, Compose, `androidx.a2ui.compose` (separate repo) |
| Data | 10 hardcoded London restaurants (`server/app/data.py`) |

## 2. Architecture

```mermaid
flowchart LR
  subgraph App[Android app]
    UI[Chat screen + A2UI surface renderer]
    Cat[Registered catalog\nRESTAURANT_CATALOG_ID\n8 generic + 3 native]
  end
  subgraph Server[server/app]
    WS[main.py\n/ws, one turn per socket]
    Agent[agent.py\nLangGraph ReAct + memory per sessionId]
    Tools[tools.py\nlist_restaurants, get_restaurant_details,\nget_todays_offer, get_cashback]
    Data[data.py\n10 restaurants, offer, cashback]
    UIpy[ui.py\nprops mapping, validation, tap path]
    Catalogs[catalogs.py\nCATALOG_ID, CATALOG, PROCESSOR, PROMPT_SNIPPET]
  end
  LLM[(LLM via OpenRouter)]
  UI <-- WebSocket JSON frames --> WS
  WS --> Agent --> LLM
  Agent --> Tools --> Data
  Tools --> UIpy
  WS --> UIpy
  UIpy --> Catalogs
  Agent -. system prompt includes PROMPT_SNIPPET .-> Catalogs
  Cat -. same id .- Catalogs
```

| File | Responsibility |
|---|---|
| `main.py` | The turn: validate the app's frame, run agent or tap path, heartbeats, close |
| `protocol.py` | Builders for the five server frames |
| `agent.py` | System prompt, LLM client, LangGraph agent with `MemorySaver` keyed by `sessionId` |
| `tools.py` | The tools; they only read `data.py` and return component-ready props |
| `data.py` | Raw records and lookups |
| `ui.py` | **Record → props mapping**, LLM reply → frames with validation, tap → frames without LLM |
| `catalogs.py` | **The contract**: the one catalog the LLM may use and the app draws |
| `catalog/restaurant_catalog.json` | JSON schemas of the 3 native components |

## 3. One turn

```mermaid
sequenceDiagram
  participant A as App
  participant S as main.py
  participant G as Agent (LLM + tools)
  participant U as ui.py
  A->>S: open /ws
  A->>S: userMessage {sessionId, text, a2uiClientCapabilities}
  S-->>A: turnStart {turnId}
  par every 2 s
    S-->>A: keepWaiting
  and
    S->>G: run_agent(sessionId, text)
    G->>G: tool calls (list_restaurants …)
    G-->>S: "Here you go: <a2ui>…Express…</a2ui>"
    S->>U: reply_to_frames(reply, turnId)
    U-->>S: agentText + a2ui createSurface + a2ui updateComponents (or SORRY)
  end
  S-->>A: agentText, a2ui, a2ui
  S-->>A: turnCompleted {turnId}
  S-->>A: close
  Note over A,S: Card tap: new socket, userAction show_details →<br/>ui.details_frames(restaurantId) — no LLM
```

Every frame, with real JSON: [`protocol.md`](../.claude/skills/a2ui-restaurant-agent/protocol.md).

## 4. The A2UI protocol here

- **App → server**: exactly one frame per socket, `userMessage` (text) or `userAction` (a card tap,
  `action.name = "show_details"`, `action.context.restaurantId`). Both carry `sessionId` and
  `a2uiClientCapabilities.v0.9.supportedCatalogIds`.
- **Server → app**: `turnStart`, `keepWaiting` (every 2 s), `agentText`, `a2ui`, `turnCompleted`, close.
- An `a2ui` frame wraps exactly one A2UI v0.9 message: `{"type":"a2ui","message":{"version":"v0.9", …}}`.
  A surface is `createSurface {surfaceId, catalogId}` then `updateComponents {surfaceId, components}`,
  a flat list where one component has `id: "root"` and children are referenced by id.
- Every component property is a **string**.
- Errors never break the turn: the app always gets `turnCompleted`.

## 5. The catalog

One catalog id, identical on both sides: `https://example.com/catalogs/restaurant/v0_9/rev2/catalog.json`.

- **8 generic blocks** from the official v0.9 basic catalog: `Text, Image, Icon, Row, Column, Card, Button, Divider`,
  plus the basic functions, notably `openUrl` (a Button opens Maps / dialer / web on the phone, no server turn).
- **3 native components**: `RestaurantList`, `RestaurantCard`, `RestaurantDetails` (schemas in `restaurant_catalog.json`).

`catalogs.py` derives the catalog from the SDK's `BasicCatalog`, builds `PROCESSOR`
(validation + compilation) and `PROMPT_SNIPPET` (the Express grammar and every component signature,
appended to the system prompt). So the LLM's instructions, the validator and the app's renderer all
come from one definition. Details: [`catalog.md`](../.claude/skills/a2ui-restaurant-agent/catalog.md).

## 6. Tools and data mapping

The central idea: **the LLM copies, it does not compose values.**

```
data.py record → ui.card_props / ui.details_props → tool result → LLM writes Express → SDK validates → ui.py checks → frames
```

- `ui.card_props(r)` / `ui.details_props(r)` are the *only* place a record becomes component props:
  numbers become strings (`"4.6"`), lists are joined, keys equal property names.
- Tools return those props directly, so the LLM fills `RestaurantCard("r2", "Sakura Sushi Bar", …)` by copying.
- URLs (`directionsUrl`) are built in `data.py`, never by the LLM.
- The tap path uses the same `details_props`, so a tap and an LLM answer show identical data.

The server then checks the reply (`ui.reply_to_frames`):
1. SDK parse + validation against the catalog (unknown component, missing property, bad syntax → error).
2. `surfaceId` overwritten with `turn-<turnId>`.
3. Every component's `restaurantId` property looked up in `data.py`; one invented id rejects the whole reply
   (the id inside a card's `Event` context is not checked; a bad one fails only when tapped).
4. Any error or empty reply → `agentText` "Sorry, I couldn't show that. Please try again."

Details and the prompt rules: [`data-and-tools.md`](../.claude/skills/a2ui-restaurant-agent/data-and-tools.md).

## 7. Design decisions and why

| Decision | Why | Cost |
|---|---|---|
| One WebSocket per turn | No connection state to manage on mobile; a turn is self-contained | A connect per message |
| `keepWaiting` every 2 s | Keeps mobile networks and proxies from dropping a slow LLM turn; lets the app show progress | Small chatter |
| LLM writes A2UI Express, SDK compiles to JSON | Express is short and easy for the LLM; the SDK validates against the catalog, so the app never gets a surface it cannot draw | Depends on the `a2ui` SDK |
| No macros (removed) | The SDK's prompt snippet + validation made a custom macro layer unnecessary | LLM writes all card arguments |
| One mixed catalog (generic + native) | A surface uses exactly one catalog; mixing lets a native card sit next to generic text; new generic cards ship server-only | Native changes still need an app release |
| Strings everywhere | Catalog props are `DynamicString`; one rule avoids number/format bugs across LLM, server and app | App parses numbers when needed |
| Tools return ready props and URLs | The LLM copies instead of formatting or inventing | Props mapping lives in `ui.py` |
| Server owns `surfaceId` and checks ids | The LLM's identifiers are never trusted; no invented restaurants on screen | Whole reply rejected on one bad id |
| Card tap skips the LLM | Fast, free, deterministic | The tap is not in conversation memory |

## 8. Extending it

**A new card from generic blocks** (offer, cashback, booking, tip) — server only, no app release:
data function in `data.py` (incl. URLs) → `@tool` in `tools.py` + add to `TOOLS` → one line in
`GENERIC_BLOCKS_PROMPT` naming the tool and the card shape → tests. Worked example:
[`adding-a-card.md`](../.claude/skills/a2ui-restaurant-agent/adding-a-card.md).

**A new native component** — needs an app release: schema in `restaurant_catalog.json` plus its `$defs.anyComponent` entry (all props
`DynamicString`, all required), name in `NATIVE_COMPONENTS`, a `ui.<name>_props` mapping, a tool, a
prompt rule, tests, and the app registers and draws it under the same catalog id.
Watch out: installed apps without the component cannot draw surfaces using it. Catalog revisions
(serving an older catalog to older apps) were removed on 2026-12-15; decide with the owner before
bringing them back.

**Changing the catalog id** — `CATALOG_ID` (server), `RESTAURANT_CATALOG_ID` (app) and
`scripts/chat_cli.py` together.

## 9. Testing

```bash
cd server
.venv/bin/pytest -q                                             # unit tests: data, catalog, ui, agent, websocket
.venv/bin/uvicorn app.main:app --host 0.0.0.0 --port 8000       # run (needs OPENROUTER_API_KEY in .env)
.venv/bin/python scripts/chat_cli.py "give me restaurants nearby"
.venv/bin/python scripts/chat_cli.py --tap r3                   # card tap, no LLM call
.venv/bin/python scripts/chat_cli.py --raw "nearby"             # full A2UI JSON
.venv/bin/python scripts/chat_cli.py "what's my cashback?"      # generic-block card
```

`tests/test_ui.py` is the model for new UI tests: helpers `_a2ui(frames)` / `_components(frames)`
read `frame["message"]`; each generic card has a `*_compiles` test; invented ids, broken blocks,
missing properties and components outside the catalog each have an apology test.

## 10. Known limits

- Data is hardcoded; "nearby" always means the 10 restaurants (no GPS).
- Conversation memory is in-process (`MemorySaver`); it is lost on restart and not shared across server instances.
- The Android app lives in a separate repo; this repo describes it at contract level only.
- Whether the app's `openUrl` handler opens `tel:` links is not verified here.
