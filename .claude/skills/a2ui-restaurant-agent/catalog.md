# The catalog: the contract with the app

`server/app/catalogs.py`. One catalog, one id, shared by server and app:

```python
CATALOG_ID = "https://example.com/catalogs/restaurant/v0_9/rev2/catalog.json"   # == Android RESTAURANT_CATALOG_ID
GENERIC_COMPONENTS = ["Text", "Image", "Icon", "Row", "Column", "Card", "Button", "Divider"]
NATIVE_COMPONENTS = ["RestaurantList", "RestaurantCard", "RestaurantDetails"]
CATALOG = BasicCatalog().derive(catalog_id=CATALOG_ID, components=[*GENERIC_COMPONENTS, *_native_components()])
PROCESSOR = A2uiRequestProcessor(catalogs=[CATALOG])
PROMPT_SNIPPET = PROCESSOR.prompt_snippet   # Express grammar + every component/function signature, appended to the system prompt
```

The catalog sets three things at once: what the LLM is told it may use (`PROMPT_SNIPPET`), what
validation accepts (`PROCESSOR`), and the `catalogId` in `createSurface`. A component outside the
catalog (e.g. the basic `Slider`) fails validation → apology.

## Generic blocks (official A2UI v0.9 basic catalog)

`Text, Image, Icon, Row, Column, Card, Button, Divider`, with the official names and properties, plus all
basic functions. The one that matters: **`openUrl`** — a Button opens Maps, the dialer or the web on
the phone, no server turn:

```
go = Button(child=goLabel, action=openUrl(url="https://www.google.com/maps/dir/?api=1&destination=51.5136,-0.1316"))
goLabel = Text("Directions")
```
compiles to `"action": {"functionCall": {"call": "openUrl", "args": {"url": "https://…"}}}`.
Phone: `openUrl(url="tel:<phone>")`.

Android implements each generic block through the library's `A2uiBasicCatalogV1.<Name>` interface
(names and properties fixed by the library; the app only writes the Compose drawing).

## Native components (`server/app/catalog/restaurant_catalog.json`)

JSON Schema per component: `allOf` `ComponentCommon` + properties, every property a `DynamicString`,
all required, `unevaluatedProperties: false`.

| Component | Properties (all strings) |
|---|---|
| `RestaurantList` | `children` (RestaurantCard ids) |
| `RestaurantCard` | `restaurantId, name, imageUrl, rating, cuisine, address, lat, lng`, `action` (Event, fired on tap) |
| `RestaurantDetails` | the card's eight + `priceRange, phone, hours, description, popularDishes` (comma-joined) |

Express (positional, in schema order):
```
c1 = RestaurantCard("r2", "Sakura Sushi Bar", "https://picsum.photos/seed/r2/800/500", "4.8", "Japanese", "12 Wardour St, London W1D 6QF", "51.5113", "-0.1325", Event("show_details", {restaurantId: "r2"}))
root = RestaurantList([c1])
```

Natives and generics mix in one surface: `root = Column([Text("Top pick", variant="h3"), c1])`.

## Which to use

- A restaurant (list, card, details) → always the native component. Never rebuild a restaurant from `Card`/`Text`.
- Anything else that is clearer as UI (offer, cashback, booking, tip) → generic blocks. Server-only change.
- Plain chat, no results, off-topic → no `<a2ui>` block at all.

## Changing the catalog

- New generic-block card: no catalog change.
- New/changed native component: add its schema under `components` in `restaurant_catalog.json` and a `{"$ref": "#/components/<Name>"}` entry in `$defs.anyComponent.oneOf`, its name to `NATIVE_COMPONENTS`, and ship the app that draws it. Installed apps that lack it cannot draw surfaces using it — tell the owner; catalog revisions were removed on 2026-12-15 and re-adding them is their call.
- New catalog id: change `CATALOG_ID` (server), `RESTAURANT_CATALOG_ID` (app) and `scripts/chat_cli.py` together.
