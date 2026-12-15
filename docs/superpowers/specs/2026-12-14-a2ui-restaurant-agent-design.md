# A2UI Restaurant Agent — Design

Date: 2026-12-14 · Status: approved in conversation, ready to plan

> **Revised 2026-12-15:** §4 (capabilities field, v0.9), §5 (catalog), §6 (macros — dropped), §7, §10 (catalog) and §11 are superseded by `2026-12-15-mixed-catalog-design.md`. The build runs A2UI **v0.9** with A2UI Express and no macros.

## 1. Intent

Learn and demo, end to end, how an LLM agent drives native mobile UI with the A2UI protocol:
a user types "give me restaurants nearby" in an Android chat, and the agent answers with
native restaurant cards (photo, name, rating, address, "Navigate" button that opens Google
Maps). Tapping a card shows a details card. This is a reference build the owner will later
port into their real app, so **clarity beats cleverness** everywhere.

## 2. Goals, non-goals, anti-goals

Goals
- A small Python agent (LangChain + LangGraph) with tools over 10 hardcoded restaurants (simple RAG: the agent looks data up, never invents it).
- A2UI **v1.0** end to end, using **macros** on the server so the LLM writes tiny calls, not A2UI JSON.
- A custom catalog rendered by **native Compose components** using the app's own design system.
- One WebSocket per turn: `turnStart` → `keepWaiting`… → content → `turnCompleted` → close.
- Two plans (server, Android) clear enough to build without asking questions.

Non-goals
- Real GPS / distance. "Nearby" always returns the same hardcoded restaurants.
- Auth, persistence across server restarts, multiple server instances, push notifications.
- Streaming tokens, retries, offline mode.
- Integrating into the owner's existing app (this is a standalone sample).

Anti-goals (failure even if it "works")
- Architecture ceremony: DI frameworks, navigation libraries, repository layers, clean-architecture modules.
- The LLM emitting raw A2UI JSON or restaurant data it made up.
- The app needing to understand macros or the server knowing about Compose.

## 3. Components

```
┌──────────────── Android sample app ────────────────┐        ┌──────────────────── Python server ─────────────────────┐
│ ChatScreen (Compose)                               │        │ FastAPI  /ws  (main.py)                                │
│   ├─ user / agent text bubbles                     │  WS    │   ├─ turn runner: turnStart, heartbeat, close          │
│   └─ A2uiSurface per turn  ◄── A2uiMessageProcessor│◄──────►│   ├─ userMessage  → LangGraph agent (agent.py)         │
│ ChatViewModel                                      │ 1 per  │   │      ├─ tools.py: list_restaurants, get_details    │
│   ├─ TurnSocket (OkHttp, one socket per turn)      │ turn   │   │      └─ ChatOpenAI → OpenRouter                     │
│   └─ routes frames by "type"                       │        │   ├─ userAction   → direct (no LLM)                     │
│ RestaurantCatalog (A2uiCatalog)                    │        │   └─ ui.py: parse <a2ui> → MacroExpander → A2UI 1.0  │
│   ├─ RestaurantList / RestaurantCard / Details     │        │ catalog/restaurant_catalog.json (the contract)         │
│   └─ Navigate (Maps intent) / Call (tel: intent)   │        │ data.py: 10 restaurants                                 │
└────────────────────────────────────────────────────┘        └────────────────────────────────────────────────────────┘
```

## 4. Wire protocol (app ⇄ server)

Endpoint: `ws://<host>:8000/ws`. Every frame is one JSON text message with a `type`.

App → server (exactly one frame, first thing after connect):
```json
{"type":"userMessage","sessionId":"<uuid>","text":"give me restaurants nearby"}
{"type":"userAction","sessionId":"<uuid>","action":{ ...A2UI 1.0 "action" object... }}
```

Server → app, in order:
```json
{"type":"turnStart","turnId":"<uuid>"}
{"type":"keepWaiting"}                                   // every 2 s until content is ready
{"type":"agentText","text":"Here are some places near you:"}   // 0..1
{"type":"a2ui","message":{"version":"1.0","createSurface":{...}}}  // 0..n
{"type":"turnCompleted","turnId":"<uuid>"}               // then the server closes the socket
```

Rules
- `sessionId` is generated once per app launch; the server uses it as the LangGraph `thread_id` (conversation memory) and to keep one `MacroExpander` per session.
- Each turn's A2UI surface id is `turn-<turnId>` (the server rewrites `surfaceId` on every A2UI message it sends). Surfaces are never replaced or deleted; the app appends them to the chat like bubbles.
- A turn always ends with `turnCompleted`, also on errors (preceded by an apology `agentText`).
- The app treats 15 s without any frame as a dead turn.

## 5. The catalog contract (option B — custom catalog, native components)

Defined **once** in `server/app/catalog/restaurant_catalog.json` (A2UI v1.0 catalog schema).
Catalog id: `https://example.com/catalogs/restaurant/v1/catalog.json`.
The server loads it for the prompt and validation; Android implements each component natively
under the same catalog id. Property names below must match exactly on both sides.

| Component | Properties (type) |
|---|---|
| `RestaurantList` | `children` (ChildList) |
| `RestaurantCard` | `restaurantId`, `name`, `imageUrl`, `rating` ("4.6"), `cuisine`, `address`, `lat` ("51.5123"), `lng` ("-0.1201"), `action` (Action — the tap) |
| `RestaurantDetails` | `restaurantId`, `name`, `imageUrl`, `rating`, `cuisine`, `priceRange` ("$$"), `address`, `lat`, `lng`, `phone`, `hours`, `description`, `popularDishes` ("Margherita, Carbonara, Tiramisu") |

All data properties are **DynamicString** (literal strings from the macros). Reason: the Compose
A2UI docs only show `dynamicString`, `stringEnum`, `componentId`, `action` and `childList`
property types, and every field is display-only, so strings keep both sides trivially in sync.

Native-only behaviour (not in the catalog, decided by the app): the **Navigate** button opens
`https://www.google.com/maps/dir/?api=1&destination=<lat>,<lng>` (Google Maps if installed,
browser otherwise); the **Call** button opens `tel:<phone>`. Neither goes to the server.

## 6. Macros (server only)

| Macro (what the LLM writes) | Expands to |
|---|---|
| `RestaurantResults(ids: list[str])` | `RestaurantList(children=[RestaurantCard(... data looked up from data.py ..., action=event "show_details" {restaurantId})])` |
| `RestaurantDetailsCard(restaurant_id: str)` | `RestaurantDetails(... all fields from data.py ...)` |

The LLM only ever writes IDs: `root = RestaurantResults(["r2","r6","r1"])`. The server fills in
names, images, ratings — this is where the token saving comes from, and it also guarantees the
UI shows real data. Unknown IDs raise → the turn becomes an apology text.

## 7. How a reply becomes text or UI

System prompt rules: if the answer contains restaurants, put UI in one `<a2ui>…</a2ui>` block
using only the two macros; optionally one short sentence before it; otherwise plain text.
The server parses the final LLM message: `TextPart` → one `agentText` frame; `A2uiPart` →
`MacroExpander.transform_to_transport` → `a2ui` frames. If parsing/expansion fails: apology
`agentText`, raw output logged, no retry.

## 8. Flows

1. **Text turn** — app opens socket, sends `userMessage` → `turnStart` → heartbeats while the
   ReAct agent calls `list_restaurants` → LLM writes `RestaurantResults([...])` → `agentText` +
   `a2ui createSurface` → `turnCompleted` → close.
2. **Card tap** — `RestaurantCard` dispatches action `show_details {restaurantId}` → app opens a
   new socket, sends `userAction` → server skips the LLM and runs the Express text
   `root = RestaurantDetailsCard("<id>")` through the same parse/expand pipeline → `a2ui` → close.
3. **Name lookup** ("tell me about Luigi's") — agent calls `get_restaurant_details`, writes
   `RestaurantDetailsCard("r1")`.
4. **No match / off-topic** — plain `agentText` only.

## 9. Edge cases and decided behaviour

| Case | Behaviour |
|---|---|
| No restaurants match a filter | Agent replies in text ("No sushi places nearby…") |
| LLM uses an unknown restaurant id / broken `<a2ui>` | Apology `agentText`, turn completes |
| OpenRouter error or no answer in 60 s | Apology `agentText`, turn completes |
| Invalid / unknown first frame from app | `agentText` "I didn't understand that request.", turn completes |
| Unknown action name | Same as above |
| Socket drops mid-turn (app side) | Server cancels the turn task; app shows "Connection lost" bubble with a Retry button that resends the same frame |
| No frame for 15 s | App closes the socket and shows the same "Connection lost" bubble |
| User sends while a turn runs / taps an old card while busy | Send button disabled and taps ignored until `turnCompleted` |
| Empty message | Send button disabled |
| Image fails to load | Neutral placeholder in the card |
| Maps app missing | The https Maps URL opens in the browser |
| Server restarts | Memory is lost; the next turn just starts a fresh conversation |
| Taps are not added to LLM memory | Accepted for the demo ("tell me more about it" after a tap may lack context) |

## 10. Approaches considered

- **Catalog**: (A) macros over the basic catalog — design lives on the server, app only themes it;
  (B, **chosen**) custom catalog with native Compose components + macros that take only IDs —
  owner's design system, largest token saving; cost: changing card fields needs an app release.
- **Connection**: (A, **chosen**) one socket per turn, memory via `sessionId`/`thread_id` — nothing long-lived to break on mobile;
  (B) one socket per chat — needs heartbeats, reconnect, resume, background handling.
- **Taps**: direct server handling, **no LLM** (chosen) vs. routing through the LLM (slower, costs tokens).
- **keepWaiting**: plain heartbeat every 2 s (chosen) vs. progress messages.
- **Server agent**: LangGraph prebuilt `create_react_agent` (chosen) vs. hand-built `StateGraph` (2× code, same behaviour) vs. plain LangChain loop (not LangGraph).
- **Android**: one Activity + one ViewModel + OkHttp + kotlinx.serialization (chosen) vs. Ktor client.
- **Protocol version**: A2UI **v1.0 end to end** (chosen, owner's decision) vs. a 1.0→0.9 converter on the server.

## 11. Constraints and risks

- **A2UI v1.0 on Android is unconfirmed.** `androidx.a2ui.compose` 1.0.0-alpha03 docs state no
  protocol version, and alpha01 aligned its basic catalog id to `.../v0_9/...`. The owner chose
  to target 1.0 and wait for library support rather than convert. The server can be built and
  tested alone meanwhile (CLI client).
- The Compose docs don't name the class emitted by `A2uiMessageProcessor.outboundEvents`; the
  testing docs show `A2uiEventAction` (`eventName`, `context`). The Android plan maps that to the
  A2UI 1.0 `action` JSON; confirm the class on first build.
- a2ui-agent-sdk API names come from a2ui.org/guides/macros; the `Catalog` JSON loader and the
  event-action builder name must be confirmed against the SDK README on first build.
- OpenRouter key lives only in `server/.env` (git-ignored). The key pasted in chat must be rotated.

## 12. Calls made by the designer (owner can override)

Images from `https://picsum.photos/seed/<id>/800/500`; model via `OPENROUTER_MODEL` env
(default `anthropic/claude-haiku-4.5`, any tool-calling model works); heartbeat 2 s; LLM timeout
60 s; client idle timeout 15 s; Navigate/Call are native buttons inside the components (no
`openUrl` round trip); restaurant coordinates around central London.

## 13. Left to the builder

Visual styling of the components (owner's design system), exact copy of bubbles, log format,
FastAPI/uvicorn run flags.
