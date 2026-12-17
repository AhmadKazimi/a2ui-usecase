# A2UI Skill + Engineer Guide — Design

Date: 2026-12-17 · Status: waiting for owner approval

## Intent
Share how this project implements A2UI with AI engineers building agents **in the same domain**
(restaurant / food app with an agent that answers with native UI). Two readers, two deliverables:
- their **coding agent** loads a skill while building;
- the **engineer** reads a guide to understand the design and its reasons.

## Goals
- An agent with the skill builds a correct A2UI v0.9 turn: right frames, right catalog, validated
  Express, data mapped from tools, no invented ids.
- An engineer with the guide can explain the high-level design and extend it (new generic card vs
  new native component).
- Focus: the A2UI protocol, the tools, the data → component mapping.

## Non-goals
- Android implementation code (not in this repo). The app is covered at contract level only:
  what it sends, the catalog id it registers, the components it must draw.
- LLM provider / hosting choices beyond "any tool-calling model".

## Anti-goals
- A skill that restates the repo file by file (it must teach the rules, not be a code tour).
- Guidance that drifts from the code: every rule must match `server/app/*` as it is today.

## Approaches (owner picked A)
- **A. Skill with reference files + separate markdown engineer guide.** Each written for its reader. Chosen.
- B. One file for both: too long for the agent, too terse for people.
- C. Like A but the guide is a published web page: can be done later from A's markdown.

## Design
**Skill** — `.claude/skills/a2ui-restaurant-agent/`
- `SKILL.md`: "Use when…" description (A2UI, v0.9, catalog, surface, Express, agent UI, restaurant cards);
  core principle; quick-reference table of the rules; common mistakes.
- `protocol.md`: per-turn WebSocket lifecycle and every frame (app → server: userMessage / userAction with
  `a2uiClientCapabilities`; server → app: turnStart, keepWaiting, agentText, a2ui, turnCompleted), with JSON.
- `catalog.md`: the one catalog id contract, 8 generic blocks + 3 native components + `openUrl`; when to use
  which; what needs an app release.
- `data-and-tools.md`: tools return ready-to-copy string props (`card_props`, `details_props`), prompt rules,
  server-side validation (`surfaceId` overwrite, invented-id rejection, empty reply → apology), tap path with no LLM.
- `adding-a-card.md`: one worked example end to end (data → tool → prompt → validation → test), generic-block card.

**Guide** — `docs/a2ui-implementation-guide.md`
High-level architecture diagram, sequence of one turn, each design decision with its why
(per-turn socket, no macros, one mixed catalog, strings everywhere, LLM-free tap), extension recipes,
testing (`pytest`, `scripts/chat_cli.py`), known limits.

**Testing the skill** (writing-skills TDD): baseline a fresh subagent without the skill on tasks like
"add a reservation card" and "add a native MenuCard"; record its mistakes; write the skill against them;
rerun with the skill until it complies.

## Left to the builder
Exact wording, diagram style (mermaid in markdown), which baseline tasks beyond the two above.
