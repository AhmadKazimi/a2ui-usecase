# Mixed Catalog — Server Implementation Plan

> **Update 2026-12-15: rev 1 removed.** There is now one catalog, the rev 2 one (8 generic blocks + all basic functions + the 3 native components, id `https://example.com/catalogs/restaurant/v0_9/rev2/catalog.json`). The server always answers with it, also for frames without capabilities or with other ids (it logs those). The app registers only this catalog (`restaurantCatalog(context)`, `RESTAURANT_CATALOG_ID`); the server exposes `CATALOG_ID`, `CATALOG`, `PROCESSOR`, `PROMPT_SNIPPET` and `app_lists_catalog()` instead of revisions. Everything below about rev 1, `pick_revision` or keeping rev 1 for a release is history.

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** The server serves catalog rev 2 (8 generic A2UI blocks + the 3 native restaurant components + `openUrl`) to apps that advertise it, keeps rev 1 for older apps, and can ship a new card ("Today's offer") with no app release.

**Architecture:** `app/catalog/` holds one JSON per revision. A small registry in `ui.py` keeps one `A2uiRequestProcessor` per revision (prompt snippet + validation). `main.py` reads `a2uiClientCapabilities` from the app's frame, picks the revision, and passes it down; `agent.py` keeps one compiled agent per revision (the prompt differs). The LLM still writes A2UI Express; restaurant ids are still checked against `data.py`.

**Tech Stack:** as today — FastAPI, LangGraph `create_react_agent`, a2ui SDK, pytest.

**Spec:** `docs/superpowers/specs/2026-12-15-mixed-catalog-design.md` (revises `2026-12-14-a2ui-restaurant-agent-design.md`).

## Global Constraints

- Repo: `/Users/kazimi/PycharmProjects/a2ui-usecase/server`. Tests: `.venv/bin/python -m pytest -q`.
- Protocol `v0.9`. Catalog ids:
  rev 1 `https://example.com/catalogs/restaurant/v0_9/catalog.json` (today's file, unchanged),
  rev 2 `https://example.com/catalogs/restaurant/v0_9/rev2/catalog.json`.
- Capabilities shape: `{"v0.9": {"supportedCatalogIds": [ … ]}}` under the frame key `a2uiClientCapabilities`.
- Selection: first id in the app's list that the server holds; missing field → rev 1; nothing supported → text-only turn.
- One catalog per turn: its prompt snippet, its validation, its id in `createSurface`.
- Generic component definitions come from the official v0.9 basic catalog — never hand-written.

## Review Focus

1. A frame with no capabilities (today's app) gets exactly today's behaviour (Task 2 + Task 4 tests).
2. A reply using `Text`/`Button` under rev 1 is rejected → apology text, no surface (Task 3 test).
3. Unknown or malformed `a2uiClientCapabilities` never crashes the turn (Task 2 test).
4. The card-tap path renders details under the app's revision (Task 4 test).
5. A made-up restaurant id is still rejected under rev 2 (Task 3 test).

## File Structure

```
app/catalog/restaurant_catalog.json        rev 1 (unchanged)
app/catalog/restaurant_catalog_rev2.json   rev 2: 8 basic components + 3 native + openUrl
app/catalogs.py                            REVISIONS, pick_revision(capabilities) -> Revision | None
app/ui.py                                  one processor per revision; reply_to_frames(..., revision)
app/main.py                                reads capabilities; passes revision; fixes tap path
app/agent.py                               prompt rule for generic vs native; one agent per revision
app/data.py, app/tools.py                  + TODAYS_OFFER data + get_todays_offer tool (demo)
scripts/chat_cli.py                        + --catalog rev1|rev2 flag
tests/test_catalogs.py, test_ui.py, test_main.py
```

### Task 1: Catalog rev 2 file

**Files:** `app/catalog/restaurant_catalog_rev2.json`, `scripts/build_rev2_catalog.py`, `tests/test_catalogs.py`

- [ ] Failing test: rev 2 loads with `Catalog.from_json`; its component names are exactly the 8 generic + 3 native;
  the native definitions equal rev 1's; `openUrl` is in its functions.
- [ ] Run `.venv/bin/python -m pytest -q tests/test_catalogs.py`. Expected: fail (file missing).
- [ ] Write `scripts/build_rev2_catalog.py`: take the 8 definitions + `openUrl` from the SDK's
  `a2ui.core.basic_catalog.v0_9` (or, if it can't export JSON, from the official
  `https://a2ui.org/specification/v0_9/catalogs/basic/catalog.json`), merge with rev 1's native components, write the file.
  Ledger which source worked. Commit the generated JSON.
- [ ] Run again. Expected: pass.
- [ ] Commit `feat(server): catalog rev 2 with generic building blocks`.

### Task 2: Pick the revision from the app's capabilities

**Files:** `app/catalogs.py`, `tests/test_catalogs.py`

- [ ] Failing tests for `pick_revision(caps)`: `None` → rev 1; `[rev2]` → rev 2; `[rev1]` → rev 1;
  `[unknown, rev2]` → rev 2; `[unknown]` → `None`; malformed (not a dict, missing `v0.9`, ids not a list) → rev 1, logged.
- [ ] Run `.venv/bin/python -m pytest -q tests/test_catalogs.py`. Expected: new tests fail.
- [ ] Implement with a plain ordered dict `REVISIONS = {id: Revision(id, path)}`. Use the SDK's
  `resolve_catalogs` only if it gives the same results for these cases; the `None` → rev 1 rule is ours.
- [ ] Run again. Expected: pass. Commit `feat(server): choose catalog revision per app`.

### Task 3: Validate and compile per revision

**Files:** `app/ui.py`, `tests/test_ui.py`

- [ ] Failing tests: `reply_to_frames(text, turn_id, revision)`:
  rev 2 + `root = Column([Text("Hi"), RestaurantCard(...)])` → `createSurface.catalogId == rev2` and components compiled;
  rev 1 + same reply → single apology `agentText`, no `a2ui` frame;
  rev 2 + unknown restaurant id → apology (unchanged rule);
  rev 1 + today's restaurant list → same frames as before (regression).
- [ ] Run `.venv/bin/python -m pytest -q tests/test_ui.py`. Expected: new tests fail.
- [ ] Build one `A2uiRequestProcessor` per revision at import; `PROMPT_SNIPPETS[revision.id]`.
  Pass `revision` through `get_ui_session(...).reply_to_frames`.
- [ ] Run all tests. Expected: pass. Commit `feat(server): per-revision prompt and validation`.

### Task 4: Turn runner and agent use the revision; fix card taps

**Files:** `app/main.py`, `app/agent.py`, `tests/test_main.py`

- [ ] Failing tests (agent stubbed, as existing `test_main.py` does):
  frame without capabilities → rev 1 used; frame with rev 2 → rev 2 used;
  frame advertising only unknown ids → agent text only, no `a2ui` frame;
  `userAction show_details r3` → `a2ui` frames with a `RestaurantDetails` component (today this path writes
  `RestaurantDetailsCard(...)`, a macro the pipeline no longer has, so it apologises).
- [ ] Run `.venv/bin/python -m pytest -q tests/test_main.py`. Expected: new tests fail.
- [ ] `_build_frames`: read `frame.get("a2uiClientCapabilities")` → `pick_revision`; text-only path when `None`.
  Tap path: build `root = RestaurantDetails(...)` Express from `data.get_restaurant(id)`.
  `run_agent(session_id, text, revision)`: cache one agent per revision (prompt = SYSTEM_PROMPT + that snippet);
  conversation memory stays keyed by `session_id`.
- [ ] Prompt rule in `agent.py`: restaurants → native components only; other UI → generic blocks;
  under rev 1 the generic blocks are simply not in the snippet.
- [ ] Run all tests. Expected: pass. Commit `feat(server): revision-aware turns; fix card tap details`.

### Task 5: "Today's offer" — the server-only demo card

**Files:** `app/data.py`, `app/tools.py`, `app/agent.py`, `tests/test_ui.py`

- [ ] Failing test: a reply `root = Card(Column([Text("Today's offer", variant="h3"), Text(...), Button(Text("Directions"), openUrl(maps url))]))`
  compiles under rev 2 into one surface whose button action is a `functionCall` `openUrl`.
- [ ] Add `TODAYS_OFFER` (restaurant id, title, text) to `data.py` and a `get_todays_offer` tool; prompt line:
  "for offers, build a card from the generic blocks".
- [ ] Run all tests. Expected: pass.
- [ ] `scripts/chat_cli.py --catalog rev2 "any offers today?"` prints the surface; `--catalog rev1` prints text only.
- [ ] Commit `feat(server): today's offer card from generic blocks`.

### Task 6: Docs and run notes

- [ ] README: capabilities field, revisions, how to retire rev 1 (delete file + registry entry + Android rev 1 catalog).
- [ ] Copy the 2026-12-15 spec and both plans into the server repo's `docs/superpowers/` (same files as the Android repo).
- [ ] Commit `docs(server): mixed catalog`.
