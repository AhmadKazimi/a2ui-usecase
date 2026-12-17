import pytest

from app.data import get_restaurant, list_restaurants


def test_all_ten_sorted_by_rating():
    r = list_restaurants()
    assert len(r) == 10
    assert [x["id"] for x in r][:2] == ["r2", "r6"]
    assert set(r[0]) == {"id", "name", "cuisine", "rating"}


def test_cuisine_is_case_insensitive():
    assert [x["id"] for x in list_restaurants(cuisine="italian")] == ["r1", "r9"]


def test_min_rating():
    assert [x["id"] for x in list_restaurants(min_rating=4.5)] == ["r2", "r6", "r1", "r4"]


def test_no_match_is_empty():
    assert list_restaurants(cuisine="sushi") == []


def test_get_full_record_and_unknown():
    r = get_restaurant("r1")
    assert r["name"] == "Luigi's Trattoria" and len(r["popularDishes"]) >= 2
    assert r["imageUrl"] == "https://picsum.photos/seed/r1/800/500"
    with pytest.raises(KeyError):
        get_restaurant("r99")


def test_todays_offer_comes_from_real_restaurant_data():
    from app.data import get_restaurant, todays_offer

    offer = todays_offer()
    r = get_restaurant(offer["restaurantId"])
    assert offer["restaurantName"] == r["name"] and offer["address"] == r["address"]
    assert offer["directionsUrl"] == f"https://www.google.com/maps/dir/?api=1&destination={r['lat']},{r['lng']}"


def test_cashback_comes_from_real_restaurant_data():
    from app.data import cashback, get_restaurant

    cb = cashback()
    r = get_restaurant(cb["restaurantId"])
    assert cb["restaurantName"] == r["name"] and cb["balance"]
    assert cb["directionsUrl"] == f"https://www.google.com/maps/dir/?api=1&destination={r['lat']},{r['lng']}"
