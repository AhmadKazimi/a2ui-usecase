"""LangChain tools the agent can call. They only read app/data.py — that's the 'RAG'."""

from langchain_core.tools import tool

from app import data, ui


@tool
def list_restaurants(cuisine: str | None = None, min_rating: float | None = None) -> list[dict]:
    """Find restaurants near the user. The user's location is already known.

    Optionally filter by cuisine and/or minimum rating (e.g. 4.5). Cuisine must be one of:
    Italian, Japanese, American, Indian, Mexican, Mediterranean, Vietnamese, French, Vegan.
    Map dishes to a cuisine first (sushi -> Japanese, pizza -> Italian, tacos -> Mexican).
    Returns, best rated first, every RestaurantCard property as a ready-to-copy string.
    An empty list means no match.
    """
    found = data.list_restaurants(cuisine=cuisine, min_rating=min_rating)
    return [ui.card_props(data.get_restaurant(r["id"])) for r in found]


@tool
def get_restaurant_details(restaurant_id: str) -> dict:
    """Get every RestaurantDetails property of one restaurant by id (e.g. "r1"), as strings."""
    try:
        return ui.details_props(data.get_restaurant(restaurant_id))
    except KeyError:
        return {"error": "not found"}


@tool
def get_todays_offer() -> dict:
    """Today's special offer: title, text, the restaurant's name, photo, address and directionsUrl.

    Use it when the user asks about offers, deals or discounts. Show it as a card built from the
    generic blocks if your catalog has them; otherwise describe it in plain text.
    """
    return data.todays_offer()


@tool
def get_cashback() -> dict:
    """The user's cashback: title, balance, text, the restaurant's name, photo, address and directionsUrl.

    Use it when the user asks about cashback, rewards, points or their balance. Show it as the cashback
    card built from the generic blocks if your catalog has them; otherwise describe it in plain text.
    """
    return data.cashback()


TOOLS = [list_restaurants, get_restaurant_details, get_todays_offer, get_cashback]
