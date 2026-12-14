from app.ui import SORRY, get_ui_session


def _a2ui(frames):
    return [f["message"] for f in frames if f["type"] == "a2ui"]


def _components(frames):
    out = []
    for m in _a2ui(frames):
        body = m.get("createSurface") or m.get("updateComponents") or {}
        out += body.get("components", [])
    return out


def test_text_only():
    f = get_ui_session("t1").reply_to_frames("Hi! Ask me about restaurants.", "x")
    assert f == [{"type": "agentText", "text": "Hi! Ask me about restaurants."}]


def test_results_macro_expands_with_real_data():
    out = 'Here you go:\n<a2ui>\nroot = RestaurantResults(["r2","r1"])\n</a2ui>'
    f = get_ui_session("t2").reply_to_frames(out, "abc")
    assert f[0] == {"type": "agentText", "text": "Here you go:"}
    msgs = _a2ui(f)
    assert msgs and all(m["version"] == "1.0" for m in msgs)
    assert all(next(v for k, v in m.items() if k != "version")["surfaceId"] == "turn-abc" for m in msgs)
    cards = [c for c in _components(f) if c["component"] == "RestaurantCard"]
    assert [c["restaurantId"] for c in cards] == ["r2", "r1"]
    assert cards[0]["name"] == "Sakura Sushi Bar"
    assert cards[0]["action"]["event"]["name"] == "show_details"
    assert cards[0]["action"]["event"]["context"] == {"restaurantId": "r2"}
    assert any(c["component"] == "RestaurantList" and c["id"] == "root" for c in _components(f))


def test_details_macro():
    f = get_ui_session("t3").reply_to_frames('<a2ui>root = RestaurantDetailsCard("r6")</a2ui>', "y")
    d = [c for c in _components(f) if c["component"] == "RestaurantDetails"][0]
    assert d["name"] == "Olive & Thyme" and d["phone"] and d["rating"] == "4.7"
    assert isinstance(d["popularDishes"], str) and ", " in d["popularDishes"]


def test_unknown_id_becomes_apology():
    f = get_ui_session("t4").reply_to_frames('<a2ui>root = RestaurantResults(["r99"])</a2ui>', "z")
    assert f == [{"type": "agentText", "text": SORRY}]


def test_broken_block_becomes_apology():
    f = get_ui_session("t5").reply_to_frames("<a2ui>root = (((</a2ui>", "z")
    assert f == [{"type": "agentText", "text": SORRY}]


def test_prompt_snippet_mentions_macros():
    s = get_ui_session("t6").prompt_snippet
    assert "RestaurantResults" in s and "RestaurantDetailsCard" in s


def test_empty_reply_becomes_apology():
    assert get_ui_session("t7").reply_to_frames("", "z") == [{"type": "agentText", "text": SORRY}]
