from app.data import get_restaurant
from app.catalogs import CATALOG
from app.ui import CATALOG_ID, PROMPT_SNIPPET, SORRY, card_props, details_frames, reply_to_frames


def _a2ui(frames):
    return [f["message"] for f in frames if f["type"] == "a2ui"]


def _components(frames):
    return [c for m in _a2ui(frames) for c in m.get("updateComponents", {}).get("components", [])]


def _card(rid):
    p = card_props(get_restaurant(rid))
    args = ", ".join(f'"{p[k]}"' for k in ("restaurantId", "name", "imageUrl", "rating", "cuisine", "address", "lat", "lng"))
    return f'RestaurantCard({args}, Event("show_details", {{restaurantId: "{rid}"}}))'


def test_text_only():
    f = reply_to_frames("Hi! Ask me about restaurants.", "x")
    assert f == [{"type": "agentText", "text": "Hi! Ask me about restaurants."}]


def test_cards_compile_to_v09():
    out = f"Here you go:\n<a2ui>\nc1 = {_card('r2')}\nc2 = {_card('r1')}\nroot = RestaurantList([c1, c2])\n</a2ui>"
    f = reply_to_frames(out, "abc")
    assert f[0] == {"type": "agentText", "text": "Here you go:"}
    msgs = _a2ui(f)
    assert [list(m)[1] for m in msgs] == ["createSurface", "updateComponents"]
    assert all(m["version"] == "v0.9" for m in msgs)
    assert msgs[0]["createSurface"] == {"surfaceId": "turn-abc", "catalogId": CATALOG_ID}
    assert msgs[1]["updateComponents"]["surfaceId"] == "turn-abc"
    cards = [c for c in _components(f) if c["component"] == "RestaurantCard"]
    assert [c["restaurantId"] for c in cards] == ["r2", "r1"]
    assert cards[0]["name"] == "Sakura Sushi Bar" and cards[0]["rating"] == "4.8"
    assert cards[0]["action"] == {"event": {"name": "show_details", "context": {"restaurantId": "r2"}}}
    assert {"id": "root", "component": "RestaurantList", "children": ["c1", "c2"]} in _components(f)


def test_invented_restaurant_becomes_apology():
    out = f"<a2ui>root = RestaurantList([{_card('r1').replace('\"r1\"', '\"r99\"')}])</a2ui>"
    assert reply_to_frames(out, "z") == [{"type": "agentText", "text": SORRY}]


def test_broken_block_becomes_apology():
    assert reply_to_frames("<a2ui>root = (((</a2ui>", "z") == [{"type": "agentText", "text": SORRY}]


def test_missing_property_becomes_apology():
    out = '<a2ui>root = RestaurantList([RestaurantCard("r1", "Luigi\'s")])</a2ui>'
    assert reply_to_frames(out, "z") == [{"type": "agentText", "text": SORRY}]


def test_empty_reply_becomes_apology():
    assert reply_to_frames("", "z") == [{"type": "agentText", "text": SORRY}]


def test_prompt_snippet_lists_components_not_macros():
    assert "RestaurantCard(" in PROMPT_SNIPPET and "RestaurantDetails(" in PROMPT_SNIPPET
    assert "RestaurantResults" not in PROMPT_SNIPPET


def test_details_frames_from_data():
    f = details_frames("r6", "t")
    msgs = _a2ui(f)
    assert msgs[0] == {"version": "v0.9", "createSurface": {"surfaceId": "turn-t", "catalogId": CATALOG_ID}}
    (d,) = msgs[1]["updateComponents"]["components"]
    assert d["id"] == "root" and d["component"] == "RestaurantDetails"
    assert d["name"] == "Olive & Thyme" and d["rating"] == "4.7" and d["phone"]
    assert ", " in d["popularDishes"]
    assert all(isinstance(v, str) for v in d.values())


def test_details_frames_unknown_id():
    assert details_frames("r99", "t") == [{"type": "agentText", "text": SORRY}]


def test_details_frames_pass_sdk_validation():
    from a2ui.utils import validate_payload

    validate_payload([CATALOG], [f["message"] for f in details_frames("r3", "t")])


# --- Generic blocks (spec 2026-12-15) ---------------------------------------------------------

GENERIC_CARD = (
    'root = Card(child=col)\n'
    'col = Column([title, body, go])\n'
    'title = Text("Today\'s offer", variant="h3")\n'
    'body = Text("20% off all pasta at Luigi\'s Trattoria")\n'
    'go = Button(child=goLabel, action=openUrl(url="https://www.google.com/maps/dir/?api=1&destination=51.5136,-0.1316"))\n'
    'goLabel = Text("Directions")'
)


def test_generic_card_compiles():
    f = reply_to_frames(f"<a2ui>\n{GENERIC_CARD}\n</a2ui>", "g")
    msgs = _a2ui(f)
    assert msgs[0]["createSurface"]["catalogId"] == CATALOG_ID
    by_id = {c["id"]: c for c in _components(f)}
    assert by_id["root"]["component"] == "Card"
    assert by_id["go"]["action"]["functionCall"]["call"] == "openUrl"
    assert by_id["go"]["action"]["functionCall"]["args"]["url"].startswith("https://www.google.com/maps/")


CASHBACK_CARD = (
    'root = Card(child=col)\n'
    'col = Column([title, balance, place, note, go])\n'
    'title = Text("Your cashback", variant="h3")\n'
    'balance = Text("£12.40", variant="h1")\n'
    'place = Text("at Sakura Sushi Bar")\n'
    'note = Text("5% back on every order this week.", variant="caption")\n'
    'go = Button(child=goLabel, action=openUrl(url="https://www.google.com/maps/dir/?api=1&destination=51.5,-0.1"))\n'
    'goLabel = Text("Directions")'
)


def test_cashback_card_compiles():
    from app.agent import GENERIC_BLOCKS_PROMPT

    assert "get_cashback" in GENERIC_BLOCKS_PROMPT
    by_id = {c["id"]: c for c in _components(reply_to_frames(f"<a2ui>\n{CASHBACK_CARD}\n</a2ui>", "cb"))}
    assert by_id["root"]["component"] == "Card"
    assert by_id["balance"]["variant"] == "h1"
    assert by_id["go"]["action"]["functionCall"]["call"] == "openUrl"


def test_native_card_and_generic_text_mix():
    out = f'<a2ui>\nt = Text("Top pick for you", variant="h3")\nc1 = {_card("r1")}\nroot = Column([t, c1])\n</a2ui>'
    types = {c["component"] for c in _components(reply_to_frames(out, "m"))}
    assert types == {"Column", "Text", "RestaurantCard"}


def test_component_outside_the_catalog_becomes_apology():
    out = "<a2ui>\nroot = Slider(value=3)\n</a2ui>"  # a basic component the catalog leaves out
    assert reply_to_frames(out, "s") == [{"type": "agentText", "text": SORRY}]
