# Mixed Catalog — Design (revision of 2026-12-14 spec)

> **Update 2026-12-15: rev 1 removed.** There is now one catalog, the rev 2 one (8 generic blocks + all basic functions + the 3 native components, id `https://example.com/catalogs/restaurant/v0_9/rev2/catalog.json`). The server always answers with it, also for frames without capabilities or with other ids (it logs those). The app registers only this catalog (`restaurantCatalog(context)`, `RESTAURANT_CATALOG_ID`); the server exposes `CATALOG_ID`, `CATALOG`, `PROCESSOR`, `PROMPT_SNIPPET` and `app_lists_catalog()` instead of revisions. Everything below about rev 1, `pick_revision` or keeping rev 1 for a release is history.

Date: 2026-12-15 · Status: draft, waiting for owner approval
Revises: `2026-12-14-a2ui-restaurant-agent-design.md` §4, §5, §6, §7, §10 (catalog), §11.

## 1. Why

With the 2026-12-14 design (option B), the app can draw only `RestaurantList`, `RestaurantCard` and
`RestaurantDetails`. Every new kind of card needs an app release. The owner wants new cards
(offers, reservations, tips…) to ship from the server alone, while keeping native restaurant
components where a fixed design or native behaviour matters.

## 2. What the build actually is today (recorded, not changed)

- Protocol **A2UI v0.9** end to end: `androidx.a2ui.compose` 1.0.0-alpha03 accepts only `v0.9` / `v0.9.1`.
  The 1.0 target in the original spec is dropped until the library supports it.
- **No macros.** The LLM writes A2UI Express directly (`root = RestaurantList([c1, …])`); the
  a2ui SDK validates it against the catalog and compiles it to v0.9 JSON (server `ui.py`).
  Restaurant ids are still checked against `data.py`, so made-up restaurants are still rejected.
- Catalog id in use: `https://example.com/catalogs/restaurant/v0_9/catalog.json` (call it **rev 1**).

## 3. Decision: one mixed catalog (rev 2)

Catalog **rev 2**, id `https://example.com/catalogs/restaurant/v0_9/rev2/catalog.json`, holds:

1. **8 generic building blocks**, with the exact names and properties of the official A2UI v0.9
   basic catalog: `Text`, `Image`, `Icon`, `Row`, `Column`, `Card`, `Button`, `Divider`.
   Android implements each by implementing the library's `A2uiBasicCatalogV1.<Name>` interface
   (name and properties come from the library; we write only the Compose drawing code, in the
   app's Material theme). The server takes their definitions from the official basic catalog.
2. **The 3 native components, unchanged**: `RestaurantList`, `RestaurantCard`, `RestaurantDetails`
   (same properties as the 2026-12-14 spec §5).
3. **The basic catalog's `openUrl` function**, so a generic `Button` can open Maps, `tel:` or the
   web on the device without a server turn (`action: {"functionCall": {"call": "openUrl", …}}`).

One catalog (not two side by side) because a surface uses exactly one catalog: a new card must be
able to mix a native `RestaurantCard` with generic `Text`/`Button` in the same surface.

Rule for the LLM: restaurants → native `RestaurantCard` / `RestaurantList` / `RestaurantDetails`;
anything else that needs UI → compose it from the generic blocks.

What needs an app release after this: only a new **native** component, or a change to an
existing one. A new card built from generic blocks is a server-only change.

## 4. Wire protocol change: the app says what it can draw

Every app → server frame gains the standard A2UI client-capabilities object:

```json
{"type":"userMessage","sessionId":"<uuid>","text":"…",
 "a2uiClientCapabilities":{"v0.9":{"supportedCatalogIds":["https://example.com/catalogs/restaurant/v0_9/rev2/catalog.json"]}}}
```

(`userAction` gets the same field.) Shape follows the A2UI spec; Android has
`A2uiClientCapabilities(supportedCatalogIds)` and the server SDK's `resolve_catalogs` reads it.

Server rules:
- It keeps a list of supported catalogs: **rev 2** (current) and **rev 1** (previous). Policy:
  the previous revision stays supported for **one** app release, then is removed.
- It picks the first id in the app's `supportedCatalogIds` that it supports, and uses **only that
  catalog** for the prompt snippet, validation and `createSurface.catalogId` of that turn.
- No `a2uiClientCapabilities` (today's app build) → **rev 1**. Not the SDK default, which would
  activate every catalog.
- No supported id in the list → the turn is answered as text only (no surface).
- If the LLM reply uses a component the chosen catalog lacks, validation fails and the turn ends
  with the existing apology text; the app never receives a surface it can't draw.

## 5. App behaviour changes

- `RESTAURANT_CATALOG_ID` → rev 2; that catalog registers 8 generic + 3 native components and the
  `openUrl` function. For one release the app also registers rev 1 (the 3 native components under
  the rev 1 id), so it still works against a server that hasn't been updated. It advertises only rev 2.
- `openUrl` runs locally (the library's default URL opener, or one that reuses `Intents.kt`).
  Events (`show_details`) still become a new turn, as today.
- A surface whose root fails shows "Couldn't show this result." (already in `A2uiSurfaceView`); a
  `createSurface` rejected by the processor is logged (`A2UI ERROR`) and its chat row is removed
  instead of staying empty.

## 6. Edge cases

| Case | Behaviour |
|---|---|
| Old app (rev 1, no capabilities) | Server uses rev 1: restaurant cards only, generic cards never sent |
| New app, server not yet updated | Server ignores the unknown field and sends rev 1 surfaces; the app still has rev 1 registered, so they draw |
| LLM uses a generic block inside a `RestaurantList` | Allowed by the schema; renders (children are any components) |
| `openUrl` with no app to handle it | Nothing happens, logged; no crash |
| Rev 1 removed later | Apps still on rev 1 get text-only answers |

## 7. Calls made (owner can override)

- Generic set: the 8 above, not the full 18-component basic catalog (no inputs, video, tabs, modal yet).
- Old revision supported for one release.
- Catalog ids carry the protocol version and a revision: `…/v0_9/catalog.json` (rev 1), `…/v0_9/rev2/catalog.json`.

## 8. Risks / confirm on first build

- Whether the server SDK can export the 8 basic component definitions for v0.9 (`a2ui.core.basic_catalog.v0_9.BasicCatalog`)
  or they must be copied from `https://a2ui.org/specification/v0_9/catalogs/basic/catalog.json` into `restaurant_catalog.json`.
- How the Android library wires `openUrl` for a custom `A2uiCatalog`
  (`A2uiBasicCatalogV1FunctionDefaults` / `toA2uiFunctions()`); confirm the exact call.
- The SDK may need one `A2uiRequestProcessor` per catalog revision to keep prompt and validation per app.

## 9. Implementation notes (2026-12-15, after building)

- **Android generic blocks are Google's, not hand-written.** `androidx.compose.material3:material3-a2ui:1.0.0-alpha03`
  ships a Material 3 implementation of the whole v0.9 basic catalog (`materialA2uiBasicCatalogV1`,
  `MaterialA2uiBasicCatalogV1Defaults`). The app takes the 8 components and all basic functions (incl. `openUrl`)
  from it; only the image renderer is ours (Coil). Styling follows the app's `MaterialTheme`.
- **Surfaces render with that library's public `A2uiSurface`**, which uses the catalog named in `createSurface`,
  so the screen no longer chooses a catalog.
- `openUrl` is safe by construction: the engine runs function-call actions on the device and sends only
  `event` actions to the server (`A2uiActionHandler`).
- **Server rev 2 is built in code** (`app/catalogs.py`): `BasicCatalog().derive(catalog_id=REV2, components=[8 names + rev 1's native entries])`.
  No generated JSON file.
- Express syntax for a local link: `Button(child=label, action=openUrl(url="tel:…"))` →
  `{"functionCall": {"call": "openUrl", "args": {"url": "tel:…"}}}`.
- The card-tap path was already fixed on the server (`details_frames`) before this work.
