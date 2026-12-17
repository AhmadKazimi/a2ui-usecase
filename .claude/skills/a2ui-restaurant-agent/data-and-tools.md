# Data → tools → UI, and what the server checks

## The mapping chain

```
data.py record ──▶ ui.card_props / ui.details_props ──▶ tool result ──▶ LLM copies into Express ──▶ SDK validates ──▶ ui.py checks ──▶ frames
```

`server/app/data.py` holds the raw records (numbers, lists). `server/app/ui.py` owns the **one**
mapping from a record to component properties, so tools and the tap path produce identical props:

```python
def card_props(r: dict) -> dict:          # RestaurantCard props, every value a string
    return {"restaurantId": r["id"], "name": r["name"], "imageUrl": r["imageUrl"], "rating": str(r["rating"]),
            "cuisine": r["cuisine"], "address": r["address"], "lat": str(r["lat"]), "lng": str(r["lng"])}

def details_props(r: dict) -> dict:       # RestaurantDetails props
    return card_props(r) | {"priceRange": r["priceRange"], "phone": r["phone"], "hours": r["hours"],
                            "description": r["description"], "popularDishes": ", ".join(r["popularDishes"])}
```

Rules for the mapping:
- Convert to strings here (`str(4.6)` → `"4.6"`, lists → `", ".join`), never in the prompt.
- Build URLs here too (`directionsUrl` in `data.todays_offer()` / `data.cashback()`); the LLM copies them.
- Keys are exactly the component's property names, so the LLM copies key → argument.

## Tools (`server/app/tools.py`)

LangChain `@tool` functions that only read `data.py`. The docstring is the LLM's instructions.

| Tool | Returns |
|---|---|
| `list_restaurants(cuisine=None, min_rating=None)` | list of `card_props`, best rated first; `[]` = no match. Docstring lists the valid cuisines and maps dishes → cuisine (sushi → Japanese) |
| `get_restaurant_details(restaurant_id)` | `details_props`, or `{"error": "not found"}` |
| `get_todays_offer()` | title, text, restaurantName, imageUrl, address, directionsUrl |
| `get_cashback()` | title, balance, text, restaurantName, imageUrl, address, directionsUrl |

`TOOLS = [...]` is passed to `create_react_agent` in `server/app/agent.py`.

## The prompt (`server/app/agent.py`)

`system_prompt() = SYSTEM_PROMPT + GENERIC_BLOCKS_PROMPT + PROMPT_SNIPPET`. The rules it states:
- For restaurant questions call a tool first; never answer from memory; never invent restaurants.
- With restaurants: at most one short sentence, then exactly one `<a2ui>` block.
  Several → `RestaurantCard`s in `root = RestaurantList([...])`, each with `Event("show_details", {restaurantId: "<id>"})`.
  One in detail → `list_restaurants` to find the id, `get_restaurant_details`, `root = RestaurantDetails(...)`.
- Copy every value exactly as the tool returned it, always as a quoted string.
- Nothing to show → plain text, no `<a2ui>`.
- Generic blocks for non-restaurant UI; Buttons use `openUrl`; every text/link/number shown comes from a tool result.
- Card-specific lines today: only `- for cashback alwas draw card UI` (it does not name `get_cashback`, so
  `test_cashback_card_compiles` fails); the offer card is steered only by the `get_todays_offer` docstring.
  Convention for new cards: one line naming the tool and the card shape (see `adding-a-card.md`).

## What the server checks (`ui.reply_to_frames(llm_output, turn_id)`)

1. `PROCESSOR.parse_response` splits text and `<a2ui>` parts and validates Express against the catalog
   (unknown component, missing property, syntax error → exception).
2. Text parts → one `agentText` frame.
3. Each compiled message: `surfaceId` overwritten with `turn-<turn_id>`.
4. Each component's top-level `restaurantId` property → `data.get_restaurant(id)`; `KeyError` = invented restaurant.
   The id inside an `Event(..., {restaurantId: …})` context is **not** checked; a bad one fails only when tapped (→ SORRY).
5. Any exception, or no frames at all → `[agentText(SORRY)]`, and the raw LLM output is logged.

One bad id rejects the **whole** reply: a partial list would hide the fault.

## The tap path (`ui.details_frames(restaurant_id, turn_id)`)

`main.py` sees `userAction` / `show_details` and skips the agent entirely:

```python
r = data.get_restaurant(restaurant_id)                       # KeyError → [agentText(SORRY)]; main.py still sends turnCompleted, then closes
root = {"id": "root", "component": "RestaurantDetails", **details_props(r)}
return [a2ui({"version": "v0.9", "createSurface": {"surfaceId": f"turn-{turn_id}", "catalogId": CATALOG_ID}}),
        a2ui({"version": "v0.9", "updateComponents": {"surfaceId": f"turn-{turn_id}", "components": [root]}})]
```

The tap is not added to the conversation memory. `tests/test_ui.py::test_details_frames_pass_sdk_validation`
runs these hand-built frames through the SDK validator.
