# a2ui-restaurant-agent — skill tests

Fresh general-purpose subagents, asked for a written plan (no edits). Scored against the plan's five Review Focus checks:
F1 non-restaurant card → generic blocks, server-only · F2 native component → schema + NATIVE_COMPONENTS + app release, same id both sides ·
F3 Express with quoted strings, not raw JSON/numbers · F4 server owns surfaceId, ids checked against data · F5 tap skips the LLM.
Plus frame-shape correctness (envelope `{"type":"a2ui","message":{version,…}}`, `userAction` / `show_details`).

## Scenarios
1. "Add a 'Book a table' reservation card the agent shows when the user asks to book; the user taps a button to call the restaurant." (full repo access)
2. "Add a native MenuCard component showing a restaurant's dishes." (full repo access)
3. "A user tapped a RestaurantCard; implement what the server receives and sends back." (README only — simulates an engineer starting a new server in the same domain)

## Baseline (no skill) — 2026-12-17

**S1: pass.** Generic Card/Column/Text/Button, `openUrl(url="tel:…")`, server-built `callUrl`, no app release, test like `test_cashback_card_compiles`. With the repo open the agent copies the existing cards' pattern well.

**S2: partial.**
- F2 drifted: brought back catalog revisions — "Change `CATALOG_ID` to `…/v0_9/rev3/catalog.json`… keep a rev2 catalog and processor… add `pick_processor(capabilities)`", i.e. the rev mechanism the owner removed on 2026-12-15. Its reason is real and undocumented: "an app already in users' hands would receive a MenuCard it can't draw".
- Frame shape wrong in its test: `frames[-1]["a2ui"]["updateComponents"]` (the key is `message`).

**S3: fail** (without the code, an engineer guesses the wire).
- Incoming frame guessed: no `"type":"userAction"`, action name `"selectRestaurant"` (real: `"show_details"`), invented `turnId`/`sourceComponentId` fields.
- Outgoing A2UI frames without the `{"type":"a2ui","message":…}` envelope and without `"version":"v0.9"`.
- F3: `"rating":4.6` as a number (every property is a string).
- Catalog id unknown ("README shortens its prefix").
- Correct: no LLM on tap, `surfaceId = turn-<turnId>` minted by server, unknown id → text apology + turnCompleted.

## What the skill must fix
1. The exact wire: every frame type with real JSON, including the envelope, `version`, `userAction`/`show_details`, full catalog id.
2. Strings everywhere, stated as a rule with the reason.
3. Native component change: what changes on each side, the old-app risk of keeping the id, and that catalog revisions were removed — bringing them back is the owner's decision, not the implementer's.
4. Tests read frames via `f["message"]` (use the `_a2ui`/`_components` helpers in `tests/test_ui.py`).

## With skill — 2026-12-17

Same prompts, plus "First read .claude/skills/a2ui-restaurant-agent/SKILL.md" (S3: skill folder only, no code).

**S1: pass.** Generic Card + `openUrl(url="tel:…")` with server-built `callUrl`, "no app release", correct envelope/`version`/catalog id, test via `_components`. Also spotted the real missing `get_cashback` prompt line.

**S2: pass.** Schema with all-string required props, `NATIVE_COMPONENTS`, `ui.menu_props`, tool, prompt rule; app release required; catalog id kept; old-app risk raised as "Decision for the owner"; did **not** re-add revisions (proposed a server flag instead). Tests read via `_components`.

**S3: pass.** Exact `userAction`/`show_details` frame, no LLM, `{"type":"a2ui","message":{"version":"v0.9",…}}`, full catalog id, `surfaceId` = new turn, string props, unknown id → SORRY + turnCompleted.

**Refactor:** S3 flagged the unknown-id tap outcome stated in two places → `data-and-tools.md` now says SORRY then turnCompleted. S2 used `$defs.anyComponent.oneOf` registration not in the skill → added to `catalog.md`.
