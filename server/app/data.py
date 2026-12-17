"""The 10 hardcoded demo restaurants and the two lookups the agent's tools use.

There is no GPS: "nearby" always means this list.
"""

from __future__ import annotations

_RAW = [
    ("r1", "Luigi's Trattoria", "Italian", 4.6, "$$", "18 Greek St, London W1D 4DS", 51.5136, -0.1316,
     "+44 20 7946 0101", "Mon–Sun 12:00–22:30",
     "Family-run trattoria with hand-rolled pasta and a wood-panelled dining room.",
     ["Tagliatelle al ragù", "Burrata", "Tiramisu"]),
    ("r2", "Sakura Sushi Bar", "Japanese", 4.8, "$$$", "12 Wardour St, London W1D 6QF", 51.5113, -0.1325,
     "+44 20 7946 0102", "Tue–Sun 17:30–23:00",
     "Twelve-seat counter where the chef serves omakase straight from the board.",
     ["Omakase set", "Salmon nigiri", "Miso black cod"]),
    ("r3", "The Burger Yard", "American", 4.2, "$", "45 Berwick St, London W1F 8SF", 51.5141, -0.1349,
     "+44 20 7946 0103", "Mon–Sun 11:30–23:00",
     "Smash burgers, crinkle fries and thick shakes in a lively courtyard.",
     ["Double smash burger", "Loaded fries"]),
    ("r4", "Spice Route", "Indian", 4.5, "$$", "7 Rupert St, London W1D 7PA", 51.5112, -0.1335,
     "+44 20 7946 0104", "Mon–Sat 12:00–23:00",
     "Regional Indian cooking with a charcoal tandoor and a long list of small plates.",
     ["Butter chicken", "Lamb biryani", "Garlic naan"]),
    ("r5", "Casa Fuego", "Mexican", 4.1, "$", "30 Old Compton St, London W1D 4UR", 51.5131, -0.1307,
     "+44 20 7946 0105", "Mon–Sun 12:00–00:00",
     "Street-style tacos on fresh masa tortillas and a busy mezcal bar.",
     ["Al pastor tacos", "Guacamole", "Churros"]),
    ("r6", "Olive & Thyme", "Mediterranean", 4.7, "$$", "4 Dean St, London W1D 3RW", 51.5148, -0.1325,
     "+44 20 7946 0106", "Mon–Sun 08:00–22:00",
     "Bright, airy room serving mezze, grilled fish and natural wines.",
     ["Mezze platter", "Grilled sea bream", "Baklava"]),
    ("r7", "Pho Saigon", "Vietnamese", 4.3, "$", "22 Lisle St, London WC2H 7BA", 51.5115, -0.1305,
     "+44 20 7946 0107", "Mon–Sun 11:00–22:00",
     "Steaming bowls of slow-simmered pho and crisp banh mi in Chinatown.",
     ["Beef pho", "Banh mi", "Summer rolls"]),
    ("r8", "Le Petit Bistro", "French", 4.4, "$$$", "9 Frith St, London W1D 3JB", 51.5138, -0.1312,
     "+44 20 7946 0108", "Tue–Sat 18:00–23:00",
     "Candle-lit bistro with classic French cooking and a short, careful wine list.",
     ["Steak frites", "Duck confit", "Crème brûlée"]),
    ("r9", "Napoli Wood Fire", "Italian", 4.0, "$$", "52 Charing Cross Rd, London WC2H 0BB", 51.5118, -0.1285,
     "+44 20 7946 0109", "Mon–Sun 12:00–23:00",
     "Neapolitan pizza from a 450°C wood-fired oven, ready in ninety seconds.",
     ["Margherita", "Diavola"]),
    ("r10", "Green Bowl", "Vegan", 3.9, "$", "3 Great Marlborough St, London W1F 7HT", 51.5144, -0.1392,
     "+44 20 7946 0110", "Mon–Fri 08:00–20:00",
     "Plant-based grain bowls, cold-pressed juices and good coffee.",
     ["Falafel bowl", "Açaí bowl", "Oat flat white"]),
]

RESTAURANTS: list[dict] = [
    {
        "id": rid, "name": name, "cuisine": cuisine, "rating": rating, "priceRange": price,
        "address": address, "lat": lat, "lng": lng, "phone": phone, "hours": hours,
        "description": description, "popularDishes": dishes,
        "imageUrl": f"https://picsum.photos/seed/{rid}/800/500",
    }
    for rid, name, cuisine, rating, price, address, lat, lng, phone, hours, description, dishes in _RAW
]

_BY_ID = {r["id"]: r for r in RESTAURANTS}


def list_restaurants(cuisine: str | None = None, min_rating: float | None = None) -> list[dict]:
    """Summaries (id, name, cuisine, rating), best rated first, optionally filtered."""
    found = [
        r for r in RESTAURANTS
        if (cuisine is None or r["cuisine"].lower() == cuisine.strip().lower())
        and (min_rating is None or r["rating"] >= min_rating)
    ]
    found.sort(key=lambda r: r["rating"], reverse=True)
    return [{k: r[k] for k in ("id", "name", "cuisine", "rating")} for r in found]


def get_restaurant(restaurant_id: str) -> dict:
    """The full record. Raises KeyError for an unknown id."""
    return dict(_BY_ID[restaurant_id])


# Demo for the mixed catalog (spec 2026-12-15 §5 "Proof it works"): a card the app has no native
# component for. Apps on rev 2 get it built from generic blocks; nothing in the app changes.
TODAYS_OFFER = {
    "restaurantId": "r1",
    "title": "Today's offer",
    "text": "20% off all fresh pasta until 9 pm.",
}


def todays_offer() -> dict:
    """Today's offer with the restaurant's name, photo, address and a ready-made directions URL."""
    r = get_restaurant(TODAYS_OFFER["restaurantId"])
    return TODAYS_OFFER | {
        "restaurantName": r["name"],
        "imageUrl": r["imageUrl"],
        "address": r["address"],
        "directionsUrl": f"https://www.google.com/maps/dir/?api=1&destination={r['lat']},{r['lng']}",
    }


# A second server-only card built from generic blocks: the user's cashback at one restaurant.
CASHBACK = {
    "restaurantId": "r2",
    "title": "Your cashback",
    "balance": "£12.40",
    "text": "5% back on every order this week.",
}


def cashback() -> dict:
    """The user's cashback with the restaurant's name, photo, address and a ready-made directions URL."""
    r = get_restaurant(CASHBACK["restaurantId"])
    return CASHBACK | {
        "restaurantName": r["name"],
        "imageUrl": r["imageUrl"],
        "address": r["address"],
        "directionsUrl": f"https://www.google.com/maps/dir/?api=1&destination={r['lat']},{r['lng']}",
    }
