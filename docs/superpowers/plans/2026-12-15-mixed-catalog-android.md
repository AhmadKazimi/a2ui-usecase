# Mixed Catalog — Android Implementation Plan

> **Update 2026-12-15: rev 1 removed.** There is now one catalog, the rev 2 one (8 generic blocks + all basic functions + the 3 native components, id `https://example.com/catalogs/restaurant/v0_9/rev2/catalog.json`). The server always answers with it, also for frames without capabilities or with other ids (it logs those). The app registers only this catalog (`restaurantCatalog(context)`, `RESTAURANT_CATALOG_ID`); the server exposes `CATALOG_ID`, `CATALOG`, `PROCESSOR`, `PROMPT_SNIPPET` and `app_lists_catalog()` instead of revisions. Everything below about rev 1, `pick_revision` or keeping rev 1 for a release is history.

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** The app draws catalog rev 2 (8 generic A2UI blocks + the 3 native restaurant components + `openUrl`) and tells the server which catalog it supports, so new cards can ship from the server alone.

**Architecture:** Unchanged shape (one Activity, one ViewModel, one screen). New package `catalog/basic/` with one small file per generic component, each implementing the library's `A2uiBasicCatalogV1.<Name>` interface so names and properties come from the library. `RestaurantCatalog.kt` builds two `A2uiCatalog`s: rev 2 (everything) and rev 1 (native only, kept one release). Outgoing frames carry `a2uiClientCapabilities`.

**Tech Stack:** as today — Kotlin, Compose Material 3, `androidx.a2ui.compose` 1.0.0-alpha03, OkHttp, kotlinx.serialization, Coil.

**Spec:** `docs/superpowers/specs/2026-12-15-mixed-catalog-design.md` (revises `2026-12-14-a2ui-restaurant-agent-design.md`).

## Global Constraints

- Package `com.kazimi.a2ui_usecase`; no DI, navigation library or repository layer.
- Protocol `v0.9`. Catalog ids:
  rev 2 `https://example.com/catalogs/restaurant/v0_9/rev2/catalog.json` (advertised),
  rev 1 `https://example.com/catalogs/restaurant/v0_9/catalog.json` (registered, not advertised; remove next release).
- Generic components: `Text`, `Image`, `Icon`, `Row`, `Column`, `Card`, `Button`, `Divider` — names and property keys only from `A2uiBasicCatalogV1.<Name>` (never retyped by hand).
- Native components and their properties are unchanged.
- Server work is a separate plan: `2026-12-15-mixed-catalog-server.md`. Android Tasks 1–4 don't need it; Task 5 does.
- The owner runs the app on the device; the implementer runs unit and instrumented tests only when the owner agrees.

## Review Focus

1. A rev 1 surface (old server) still draws after the change (Task 3 test).
2. A surface mixing `RestaurantCard` and generic `Text`/`Button` in one tree draws (Task 3 test).
3. `Button` with `openUrl` opens the URL locally and starts **no** server turn (Task 3 test).
4. A rejected `createSurface` leaves no empty chat row (Task 4 test).
5. Unknown `Icon` name or failed `Image` → placeholder, no crash (Task 2 tests).

## File Structure

```
app/src/main/java/com/kazimi/a2ui_usecase/
  Frames.kt                       + a2uiClientCapabilities in userMessageJson / userActionJson
  ChatViewModel.kt                + remove Surface row when its createSurface is rejected
  catalog/RestaurantCatalog.kt    RestaurantCatalogRev2 (all) + RestaurantCatalogRev1 (native only)
  catalog/basic/BasicText.kt      Text      (variant → MaterialTheme typography)
  catalog/basic/BasicImage.kt     Image     (Coil, placeholder on error; reuses RestaurantImage style)
  catalog/basic/BasicIcon.kt      Icon      (name → Material icon, unknown → nothing)
  catalog/basic/BasicLayout.kt    Row, Column (children, justify/align, weight)
  catalog/basic/BasicCard.kt      Card      (single child)
  catalog/basic/BasicButton.kt    Button    (child + action, variant → Filled/Outlined/Text)
  catalog/basic/BasicDivider.kt   Divider
  MainActivity.kt                 registers both catalogs
app/src/test/.../FramesTest.kt            + capabilities tests
app/src/test/.../ChatViewModelTest.kt     + rejected-surface test
app/src/androidTest/.../catalog/BasicComponentsTest.kt
app/src/androidTest/.../catalog/MixedSurfaceTest.kt
```

### Task 1: Advertise the catalog in every frame

**Files:** `Frames.kt`, `FramesTest.kt`

- [ ] Write failing tests: `userMessageJson` and `userActionJson` output contains
  `a2uiClientCapabilities.v0.9.supportedCatalogIds == [rev 2 id]`; existing fields unchanged.
- [ ] Run `./gradlew :app:testDebugUnitTest --tests '*FramesTest*'`. Expected: the 2 new tests fail.
- [ ] Add a `catalogIds: List<String>` parameter (default `listOf(RESTAURANT_CATALOG_ID)`) and write
  the object with `buildJsonObject`. Build it from `A2uiClientCapabilities(supportedCatalogIds)` if its
  JSON helper is public in alpha03; otherwise by hand with the same shape.
- [ ] Run the same command. Expected: all FramesTest tests pass.
- [ ] Commit `feat(android): advertise supported A2UI catalog`.

### Task 2: The 8 generic components

**Files:** `catalog/basic/*.kt`, `BasicComponentsTest.kt`

For each component: `object BasicX : A2uiBasicCatalogV1.X { @Composable override fun A2uiComponentScope.Content(...) }`,
binding properties with the interface's own `XProperty` constants. Style only from `MaterialTheme`.

- [ ] Write failing instrumented tests with `runComposeUiTest` + `A2uiTestSurface` (as `RestaurantCardComponentTest`):
  Text shows its text; `variant:"h2"` uses `titleLarge` (or the agreed mapping); Image shows placeholder for a bad URL;
  Icon with an unknown name renders nothing and doesn't crash; Row/Column render all children in order;
  Card renders its child; Button renders its child and dispatches its action on click; Divider renders.
- [ ] Run `./gradlew :app:connectedDebugAndroidTest --tests '*BasicComponentsTest*'` on the API 37 emulator. Expected: fail (classes missing).
- [ ] Implement the 8 files, smallest code that passes.
- [ ] Run again. Expected: pass.
- [ ] Commit `feat(android): generic A2UI building blocks`.

### Task 3: Catalog rev 2 (+ rev 1 kept) and openUrl

**Files:** `catalog/RestaurantCatalog.kt`, `MainActivity.kt`, `MixedSurfaceTest.kt`, `Intents.kt`

- [ ] Write failing tests:
  1. A rev 2 surface with `root = Column([Text, RestaurantCard, Button])` renders all three.
  2. A rev 1 surface with today's `RestaurantList` payload (copy from the server log) still renders.
  3. A `Button` whose action is `{"functionCall":{"call":"openUrl","args":{"url":"tel:123"}}}` calls the
     URL opener (fake injected) and emits **no** `A2uiClientEventMessage` on `outboundEvents`.
- [ ] Run `./gradlew :app:connectedDebugAndroidTest --tests '*MixedSurfaceTest*'`. Expected: fail.
- [ ] `RestaurantCatalogRev2 = A2uiCatalog(REV2_ID, components = basic 8 + native 3, functions = basic functions with openUrl)`;
  `RestaurantCatalogRev1 = A2uiCatalog(REV1_ID, native 3)`. Confirm the alpha03 call for basic functions
  (`A2uiBasicCatalogV1FunctionDefaults` / `toA2uiFunctions()`) and ledger it. The URL opener reuses `Intents.kt`
  behaviour (`ACTION_VIEW`, `runCatching`, `FLAG_ACTIVITY_NEW_TASK`).
- [ ] `MainActivity`: processor gets both catalogs; `ChatScreen` picks the catalog for a surface by its `catalogId`
  (pass a map `id → catalog` instead of one catalog).
- [ ] Run again. Expected: pass. Also run unit tests: `./gradlew :app:testDebugUnitTest`. Expected: all pass.
- [ ] Commit `feat(android): catalog rev 2 with generic blocks and openUrl`.

### Task 4: No empty row for a rejected surface

**Files:** `ChatViewModel.kt`, `ChatViewModelTest.kt`

- [ ] Write a failing unit test: after a turn adds `ChatItem.Surface("s1")`, an `A2uiClientErrorMessage` with
  `surfaceId = "s1"` on the outbound flow removes that row (drive it through an internal
  `onSurfaceError(surfaceId)` so the test doesn't need the Android JSON parser).
- [ ] Run `./gradlew :app:testDebugUnitTest --tests '*ChatViewModelTest*'`. Expected: new test fails.
- [ ] Implement: in the existing `outboundEvents` collector, `A2uiClientErrorMessage` → log (already) + `onSurfaceError`.
- [ ] Run again. Expected: pass.
- [ ] Commit `fix(android): drop chat row of a rejected surface`.

### Task 5: End to end with the updated server (owner runs it)

- [ ] Server from `2026-12-15-mixed-catalog-server.md` running. Owner checks on the device:
  restaurants still show as native cards; card tap shows details; "any offers today?" shows the
  server-only "Today's offer" card built from generic blocks; its button opens Maps locally.
- [ ] `adb logcat -s A2UI` shows `root ready` for each surface and no `A2UI ERROR`.
- [ ] Commit any fixes; update `docs/` if behaviour differs from the spec.
