---
name: a2ui-restaurant-agent
description: Use when building, extending or debugging an LLM agent that answers a mobile app with A2UI v0.9 native UI in the restaurant/food domain - WebSocket turn frames (userMessage, userAction, turnStart, keepWaiting, agentText, a2ui, turnCompleted), the catalog and catalog id, RestaurantCard/RestaurantList/RestaurantDetails, generic Card/Text/Button cards, openUrl, A2UI Express in <a2ui> blocks, agent tools that feed UI, card taps, or "Sorry, I couldn't show that" replies.
---

# A2UI Restaurant Agent

## Overview

The LLM decides **what** to show; code decides **everything it could get wrong**. The LLM writes
A2UI Express inside `<a2ui>…</a2ui>` using only catalog components and values copied from tool
results. The server validates it against the one catalog, stamps the `surfaceId`, checks every
restaurant id against the data, and sends A2UI v0.9 JSON. Taps never reach the LLM.

Reference implementation: `server/app/` (`main.py`, `protocol.py`, `ui.py`, `catalogs.py`, `tools.py`, `data.py`, `agent.py`).

## Rules

| Rule | Why |
|---|---|
| Protocol is **A2UI v0.9**; every A2UI message has `"version": "v0.9"` and travels as `{"type":"a2ui","message":{…}}` | The Android library accepts only v0.9 |
| **One** catalog id, byte-identical on server and app: `https://example.com/catalogs/restaurant/v0_9/rev2/catalog.json` | A surface draws with exactly one catalog; a mismatch draws nothing |
| LLM writes **Express**, never raw v0.9 JSON; the SDK (`PROCESSOR.parse_response`) validates and compiles | Invalid or unknown components become an apology, not a broken screen |
| **Every component property is a string** (`"4.6"`, `"51.5136"`), copied from a tool result | Catalog props are `DynamicString`; numbers fail validation |
| Tools return **ready-to-copy component props** (`ui.card_props`, `ui.details_props`) and ready-made URLs | The LLM copies, it never formats or invents |
| Server overwrites `surfaceId = "turn-<turnId>"` on every message | The LLM's ids are never trusted |
| Every component's `restaurantId` property must exist in `data.py`; otherwise the whole reply → `SORRY` (Event context id is not checked; a bad one fails only at tap time) | No invented restaurants on screen |
| A tap (`userAction`, `show_details`) builds `RestaurantDetails` from data with **no LLM call** | Fast, free, deterministic |
| Restaurants → native `RestaurantCard`/`RestaurantList`/`RestaurantDetails`; anything else → generic blocks | New generic cards ship server-only |
| One WebSocket per turn; `keepWaiting` every 2 s; always end with `turnCompleted` then close | The app never hangs, even on errors |

## Which change needs an app release

| Change | Server | App release |
|---|---|---|
| New card from generic blocks (offer, cashback, booking…) | data + tool + prompt line + test | **No** |
| Button that opens Maps / phone / web | `openUrl(url=…)` with a server-built URL | **No** |
| New or changed **native** component | schema in `app/catalog/restaurant_catalog.json` + `NATIVE_COMPONENTS` | **Yes** |
| Catalog id | `CATALOG_ID` | **Yes**, both sides together |

Keeping the same catalog id while adding a native component means apps already installed receive a
component they cannot draw. The project dropped catalog revisions (rev 1 + `pick_revision`) on
2026-12-15 and serves one catalog to everyone. Bringing revisions back is the owner's decision: raise
the risk and ask, do not silently re-add a second catalog.

## Reference files

- `protocol.md` — the turn lifecycle and every frame as real JSON (both directions)
- `catalog.md` — the catalog contract, component lists and properties, `openUrl`
- `data-and-tools.md` — tools → props mapping, the system prompt rules, server-side validation, the tap path
- `adding-a-card.md` — worked example: a generic-block card end to end, with its test

## Common mistakes

| Mistake | Correct |
|---|---|
| Sending `{"createSurface": …}` as the frame | `{"type":"a2ui","message":{"version":"v0.9","createSurface":{…}}}` |
| `"rating": 4.6` | `"rating": "4.6"` |
| Guessing the tap frame (`selectRestaurant`, `turnId`) | `{"type":"userAction","sessionId":…,"action":{"name":"show_details","context":{"restaurantId":"r3"}}}` |
| Routing a tap through the agent | `ui.details_frames(restaurant_id, turn_id)` |
| Reading frames in tests as `f["a2ui"]` | `f["message"]` — use `_a2ui()` / `_components()` in `tests/test_ui.py` |
| Rebuilding a restaurant from `Card`/`Text` | Always `RestaurantCard` / `RestaurantDetails` |
| LLM building a Maps or `tel:` URL | Tool returns `directionsUrl` / call URL; LLM copies it |
| Re-adding catalog revisions for a native component | Ask the owner first (see above) |
