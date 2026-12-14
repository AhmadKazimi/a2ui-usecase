"""LangChain tools the agent can call. They only read app/data.py — that's the 'RAG'."""

from langchain_core.tools import tool

from app import data


@tool
def list_restaurants(cuisine: str | None = None, min_rating: float | None = None) -> list[dict]:
    """Find restaurants near the user. The user's location is already known.

    Optionally filter by cuisine and/or minimum rating (e.g. 4.5). Cuisine must be one of:
    Italian, Japanese, American, Indian, Mexican, Mediterranean, Vietnamese, French, Vegan.
    Map dishes to a cuisine first (sushi -> Japanese, pizza -> Italian, tacos -> Mexican).
    Returns id, name, cuisine and rating, best rated first. An empty list means no match.
    """
    return data.list_restaurants(cuisine=cuisine, min_rating=min_rating)


@tool
def get_restaurant_details(restaurant_id: str) -> dict:
    """Get every detail of one restaurant by id (e.g. "r1"): address, phone, hours, price, dishes."""
    try:
        return data.get_restaurant(restaurant_id)
    except KeyError:
        return {"error": "not found"}


TOOLS = [list_restaurants, get_restaurant_details]
