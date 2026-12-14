"""Server-side A2UI macros. The LLM writes these short calls with ids only;
the server expands them into restaurant components filled with real data."""

from a2ui.builder.v1_0 import Action, ActionEvent
from a2ui.transformers.macros import macro

from app.data import get_restaurant
from app.restaurant_builders import RestaurantCard, RestaurantDetails, RestaurantList

_CARD_FIELDS = ("name", "imageUrl", "cuisine", "address")


def _common(r: dict) -> dict:
    return {
        "restaurantId": r["id"],
        **{k: r[k] for k in _CARD_FIELDS},
        "rating": str(r["rating"]),
        "lat": str(r["lat"]),
        "lng": str(r["lng"]),
    }


@macro
def RestaurantResults(ids: list[str]) -> RestaurantList:
    """A list of restaurant cards. Use for one or more restaurants returned by list_restaurants.

    Args:
        ids: Restaurant ids to show, in display order, e.g. ["r2", "r6"].
    """
    cards = []
    for rid in ids:
        r = get_restaurant(rid)
        cards.append(RestaurantCard(
            **_common(r),
            action=Action(event=ActionEvent(name="show_details", context={"restaurantId": rid})),
        ))
    return RestaurantList(children=cards)


@macro
def RestaurantDetailsCard(restaurant_id: str) -> RestaurantDetails:
    """Full details of one restaurant. Use when the user asks about a specific restaurant.

    Args:
        restaurant_id: The restaurant id, e.g. "r1".
    """
    r = get_restaurant(restaurant_id)
    return RestaurantDetails(
        **_common(r),
        priceRange=r["priceRange"],
        phone=r["phone"],
        hours=r["hours"],
        description=r["description"],
        popularDishes=", ".join(r["popularDishes"]),
    )


MACROS = [RestaurantResults, RestaurantDetailsCard]
