# A2UI Skill + Engineer Guide Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** A project-level skill that teaches a coding agent to build this A2UI restaurant agent correctly, plus a markdown guide that explains the design to AI engineers.

**Architecture:** Skill = short `SKILL.md` (rules table + common mistakes) linking four reference files; guide = one readable markdown doc with mermaid diagrams. Skill wording is driven by baseline failures of a fresh agent (writing-skills TDD).

**Tech Stack:** Markdown, mermaid; facts taken from `server/app/*` (FastAPI, LangGraph, a2ui SDK, A2UI v0.9).

**Spec:** `docs/superpowers/specs/2026-12-17-a2ui-skill-and-guide-design.md`

## Global Constraints

- Skill folder: `.claude/skills/a2ui-restaurant-agent/` (project level, committed to the repo).
- Guide: `docs/a2ui-implementation-guide.md`.
- Protocol: **A2UI v0.9**; catalog id `https://example.com/catalogs/restaurant/v0_9/rev2/catalog.json`.
- Catalog: generic `Text, Image, Icon, Row, Column, Card, Button, Divider` + native `RestaurantList, RestaurantCard, RestaurantDetails` + basic functions (`openUrl`).
- Frames: app → `userMessage` | `userAction` (+ `sessionId`, `a2uiClientCapabilities`); server → `turnStart`, `keepWaiting` (2 s), `agentText`, `a2ui`, `turnCompleted`, close. One WebSocket per turn at `/ws`.
- `SKILL.md` frontmatter: `name: a2ui-restaurant-agent`, description starts "Use when…", third person, no workflow summary; body under ~500 words.
- Every fact must match the code as it is; Android covered at contract level only.

## Review Focus

- Engineer asks for a new card that is **not** a restaurant (reservation, loyalty) → skill steers to generic blocks, server-only change, no app release.
- Engineer asks for a new **native** component → skill says: schema in `restaurant_catalog.json`, add to `NATIVE_COMPONENTS`, app release, same catalog id on both sides.
- Agent tempted to emit raw v0.9 JSON or numbers instead of Express with quoted strings → skill forbids both.
- Agent sets its own `surfaceId` or trusts LLM-written ids → skill says the server overwrites `surfaceId = turn-<turnId>` and checks every `restaurantId` against data.
- Card tap routed through the LLM → skill says taps build the details surface straight from data.

Each is a scenario in Task 1 and a pass condition in Task 3.

---

### Task 1: Baseline (RED)

**Files:**
- Create: `docs/superpowers/skill-tests/a2ui-restaurant-agent-baseline.md`

**Interfaces:**
- Produces: the list of observed failures (verbatim quotes) that Task 2 must address, and the 3 scenario prompts Task 3 reruns.

- [ ] **Step 1: Write the 3 scenarios into the file**
  1. "Add a 'Book a table' reservation card the agent shows when the user asks to book; the user taps a button to call the restaurant."
  2. "Add a native MenuCard component showing a restaurant's dishes."
  3. "A user tapped a RestaurantCard; implement what the server sends back."
- [ ] **Step 2: Run each scenario in a fresh general-purpose subagent, repo access, NO skill; ask for a written plan of the changes (no edits)**
- [ ] **Step 3: Score each answer against the five Review Focus lines; record verbatim the wrong choices**
Expected: at least one failure. If none fail, stop and report to the owner (nothing to fix).
- [ ] **Step 4: Commit**
```bash
git add docs/superpowers/skill-tests/a2ui-restaurant-agent-baseline.md
git commit -m "test(skill): baseline scenarios for a2ui-restaurant-agent"
```

### Task 2: Write the skill (GREEN)

**Files:**
- Create: `.claude/skills/a2ui-restaurant-agent/SKILL.md`
- Create: `.claude/skills/a2ui-restaurant-agent/protocol.md` (turn lifecycle + one JSON example per frame type, from `main.py`, `protocol.py`, `ui.py`)
- Create: `.claude/skills/a2ui-restaurant-agent/catalog.md` (catalog id contract, component lists, generic vs native rule, `openUrl`, what needs an app release; from `catalogs.py`, `restaurant_catalog.json`)
- Create: `.claude/skills/a2ui-restaurant-agent/data-and-tools.md` (tools return ready-to-copy string props via `card_props`/`details_props`; system prompt rules; `reply_to_frames` validation: Express parse, `surfaceId` overwrite, invented id → apology, empty → apology; tap path `details_frames`)
- Create: `.claude/skills/a2ui-restaurant-agent/adding-a-card.md` (worked example: cashback card — `data.cashback()` → `get_cashback` tool → prompt line → generic-block Express → test in `test_ui.py`)

**Interfaces:**
- Consumes: Task 1 failure list.
- Produces: skill files referenced by name from `SKILL.md`.

- [ ] **Step 1: Write `SKILL.md`**: overview (one sentence core principle), quick-reference rules table, "Which change needs an app release" table, common mistakes taken from Task 1 verbatim failures, links to the four files.
- [ ] **Step 2: Write the four reference files; every code/JSON excerpt copied from the current code**
- [ ] **Step 3: Fact check**: for each identifier in the skill, `grep -rn "<identifier>" server/app` returns a hit.
Expected: no identifier without a hit.
- [ ] **Step 4: Commit**
```bash
git add .claude/skills/a2ui-restaurant-agent
git commit -m "feat(skill): a2ui-restaurant-agent project skill"
```

### Task 3: Verify the skill (GREEN check + REFACTOR)

**Files:**
- Modify: `docs/superpowers/skill-tests/a2ui-restaurant-agent-baseline.md` (append "With skill" results)
- Modify: skill files as needed

- [ ] **Step 1: Rerun Task 1's 3 scenarios in fresh subagents told to read `.claude/skills/a2ui-restaurant-agent/SKILL.md` first**
- [ ] **Step 2: Score against the five Review Focus lines**
Expected: all five pass in every scenario they apply to.
- [ ] **Step 3: For each miss, tighten the skill (form per writing-skills "Match the Form to the Failure"), rerun that scenario; repeat until it passes**
- [ ] **Step 4: Commit**
```bash
git add .claude/skills/a2ui-restaurant-agent docs/superpowers/skill-tests
git commit -m "test(skill): a2ui-restaurant-agent passes scenarios"
```

### Task 4: Engineer guide

**Files:**
- Create: `docs/a2ui-implementation-guide.md`

**Interfaces:**
- Consumes: skill reference files (link to them for detail instead of repeating).

- [ ] **Step 1: Write the guide** with sections: What this is · Architecture (mermaid flowchart: app ↔ `/ws` ↔ agent ↔ tools ↔ data, processor/catalog) · One turn (mermaid sequence: message path and tap path) · The A2UI protocol · The catalog · Tools and data mapping · Design decisions and why (per-turn socket, keepWaiting, no macros, one mixed catalog, strings everywhere, server-owned surfaceId, LLM-free tap) · Extending it (generic card vs native component) · Testing (`.venv/bin/pytest -q`, `scripts/chat_cli.py` incl. `--raw`, `--tap`) · Known limits (hardcoded data, no GPS, in-memory session memory, Android not in repo) · Using the skill.
- [ ] **Step 2: Fact check as Task 2 Step 3; run `cd server && .venv/bin/pytest -q` to confirm the commands in the guide work**
Expected: identifiers all hit; tests pass.
- [ ] **Step 3: Commit**
```bash
git add docs/a2ui-implementation-guide.md
git commit -m "docs: A2UI implementation guide for AI engineers"
```
