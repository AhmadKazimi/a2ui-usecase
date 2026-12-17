# Protocol: one WebSocket per turn

Endpoint `/ws` (`server/app/main.py`). The app opens a socket, sends **exactly one** frame, reads
until `turnCompleted`, and the server closes. Frame builders: `server/app/protocol.py`.

```
app ──open /ws──▶ server
app ── userMessage | userAction ─▶
    ◀─ turnStart {turnId}
    ◀─ keepWaiting            (every 2 s while the agent works; HEARTBEAT_SECONDS = 2)
    ◀─ agentText              (0..1, the text outside <a2ui>)
    ◀─ a2ui createSurface     (0..1 per surface)
    ◀─ a2ui updateComponents
    ◀─ turnCompleted {turnId}
    ◀─ close
```

- The agent call has a 60 s timeout (`AGENT_TIMEOUT_SECONDS`); any error becomes `agentText` "Sorry, I couldn't show that. Please try again." and the turn still ends with `turnCompleted`.
- A malformed first frame → `agentText` "I didn't understand that request." + `turnCompleted`.
- App hangs up mid-turn → the server cancels the work. A second frame mid-turn is ignored.
- `turnId` is a fresh `uuid4().hex` per turn; the surface id is `turn-<turnId>`.

## App → server

Every frame carries `sessionId` (conversation memory key, LangGraph `thread_id`) and the client capabilities.

```json
{"type": "userMessage", "sessionId": "5b0e…", "text": "any sushi nearby?",
 "a2uiClientCapabilities": {"v0.9": {"supportedCatalogIds": ["https://example.com/catalogs/restaurant/v0_9/rev2/catalog.json"]}}}
```

A card tap. The app forwards the A2UI action of the tapped `RestaurantCard`:

```json
{"type": "userAction", "sessionId": "5b0e…",
 "action": {"name": "show_details", "surfaceId": "turn-8f2c", "sourceComponentId": "c1",
            "timestamp": "2026-12-17T10:00:00Z", "context": {"restaurantId": "r3"}},
 "a2uiClientCapabilities": {"v0.9": {"supportedCatalogIds": ["https://example.com/catalogs/restaurant/v0_9/rev2/catalog.json"]}}}
```

The server requires `action.name == "show_details"` and a string `action.context.restaurantId`.
A frame without capabilities (or with another id) still gets the one catalog; the server logs it.

## Server → app

```json
{"type": "turnStart", "turnId": "8f2c"}
{"type": "keepWaiting"}
{"type": "agentText", "text": "Here are two:"}
{"type": "a2ui", "message": {"version": "v0.9", "createSurface": {"surfaceId": "turn-8f2c", "catalogId": "https://example.com/catalogs/restaurant/v0_9/rev2/catalog.json"}}}
{"type": "a2ui", "message": {"version": "v0.9", "updateComponents": {"surfaceId": "turn-8f2c", "components": [
  {"id": "c1", "component": "RestaurantCard", "restaurantId": "r2", "name": "Sakura Sushi Bar",
   "imageUrl": "https://picsum.photos/seed/r2/800/500", "rating": "4.8", "cuisine": "Japanese",
   "address": "12 Wardour St, London W1D 6QF", "lat": "51.5113", "lng": "-0.1325",
   "action": {"event": {"name": "show_details", "context": {"restaurantId": "r2"}}}},
  {"id": "root", "component": "RestaurantList", "children": ["c1"]}]}}}
{"type": "turnCompleted", "turnId": "8f2c"}
```

Rules for `a2ui` frames:
- The envelope is always `{"type": "a2ui", "message": <one A2UI v0.9 message>}`; each message has `"version": "v0.9"`.
- `createSurface` comes before `updateComponents` and carries the catalog id.
- Exactly one component has `"id": "root"`. Children are referenced by id.
- Every property value is a string.

The tap reply is the same shape: `createSurface` + `updateComponents` with a single
`{"id": "root", "component": "RestaurantDetails", …}` (see `data-and-tools.md`).
