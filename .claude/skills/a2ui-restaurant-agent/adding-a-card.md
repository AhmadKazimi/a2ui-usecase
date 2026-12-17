# Worked example: a generic-block card (cashback)

A card the app has no native component for, shipped from the server alone. Same recipe for offers,
bookings, tips. Real code: `data.cashback()`, `tools.get_cashback`, `tests/test_data.py::test_cashback_comes_from_real_restaurant_data`.
`tests/test_ui.py::test_cashback_card_compiles` currently **fails**: `GENERIC_BLOCKS_PROMPT` does not yet contain the step 3 line.

## 1. Data — `server/app/data.py`

Raw values plus everything the card shows, URLs built here:

```python
CASHBACK = {"restaurantId": "r2", "title": "Your cashback", "balance": "£12.40", "text": "5% back on every order this week."}

def cashback() -> dict:
    r = get_restaurant(CASHBACK["restaurantId"])
    return CASHBACK | {"restaurantName": r["name"], "imageUrl": r["imageUrl"], "address": r["address"],
                       "directionsUrl": f"https://www.google.com/maps/dir/?api=1&destination={r['lat']},{r['lng']}"}
```

## 2. Tool — `server/app/tools.py`

```python
@tool
def get_cashback() -> dict:
    """The user's cashback: title, balance, text, the restaurant's name, photo, address and directionsUrl.

    Use it when the user asks about cashback, rewards, points or their balance. Show it as the cashback
    card built from the generic blocks if your catalog has them; otherwise describe it in plain text.
    """
    return data.cashback()

TOOLS = [..., get_cashback]
```

## 3. Prompt — one line in `GENERIC_BLOCKS_PROMPT` (`server/app/agent.py`; not yet added for cashback)

Name the tool and the card shape, e.g.:
`- Cashback, rewards or balance: call get_cashback and always show it as a Card (title, balance as h1, restaurant, note, Directions button).`

## 4. What the LLM writes

```
<a2ui>
root = Card(child=col)
col = Column([title, balance, place, note, go])
title = Text("Your cashback", variant="h3")
balance = Text("£12.40", variant="h1")
place = Text("at Sakura Sushi Bar")
note = Text("5% back on every order this week.", variant="caption")
go = Button(child=goLabel, action=openUrl(url="https://www.google.com/maps/dir/?api=1&destination=51.5113,-0.1325"))
goLabel = Text("Directions")
</a2ui>
```

No change to `ui.py`, `protocol.py`, `catalogs.py` or the app.

## 5. Tests

```python
# tests/test_data.py — the data comes from the real restaurant
def test_cashback_comes_from_real_restaurant_data():
    from app.data import cashback, get_restaurant

    cb = cashback()
    r = get_restaurant(cb["restaurantId"])
    assert cb["restaurantName"] == r["name"] and cb["balance"]
    assert cb["directionsUrl"] == f"https://www.google.com/maps/dir/?api=1&destination={r['lat']},{r['lng']}"

# tests/test_ui.py — the prompt names the tool and the Express compiles (helpers _components/_a2ui read f["message"])
def test_cashback_card_compiles():
    from app.agent import GENERIC_BLOCKS_PROMPT

    assert "get_cashback" in GENERIC_BLOCKS_PROMPT
    by_id = {c["id"]: c for c in _components(reply_to_frames(f"<a2ui>\n{CASHBACK_CARD}\n</a2ui>", "cb"))}
    assert by_id["root"]["component"] == "Card"
    assert by_id["balance"]["variant"] == "h1"
    assert by_id["go"]["action"]["functionCall"]["call"] == "openUrl"
```

Then end to end: `cd server && .venv/bin/python scripts/chat_cli.py "what's my cashback?"` (add `--raw` for the JSON).

## Variant: a native component instead

Only when the design or native behaviour must be fixed in the app. Schema in
`app/catalog/restaurant_catalog.json` (all props `DynamicString`, all required), name in
`NATIVE_COMPONENTS`, a `ui.<name>_props(r)` mapping used by the tool, a prompt rule, tests, and an
**app release** that registers the component under the same catalog id. See `catalog.md` → Changing the catalog.
