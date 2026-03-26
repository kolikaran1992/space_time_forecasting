# Knowledge Management Guide

How to keep the knowledge bank and working sessions up to date.

---

## The three-layer documentation system

| Layer | Location | Purpose | Audience |
|---|---|---|---|
| Working sessions | `working_sessions/YYYY-MM-DD.md` | Chronological log of what happened each day | You, picking up the next morning |
| Knowledge bank | `knowledge_bank/*.md` | Stable reference on a specific topic | Anyone new to the project; AI agents |
| Project guide | `space_time_forecasting/agent.md` | Structural map of the codebase | Developers and AI agents extending the project |

The key distinction: **working sessions are temporal** (what happened today), **knowledge bank is reference** (what is true). Information flows from sessions into the knowledge bank as it stabilises, not the other way around.

---

## Working sessions (`working_sessions/`)

### Naming
One file per calendar day: `YYYY-MM-DD.md`. If a topic spans multiple days, keep appending to the same file until the day rolls over.

### When to update
- At the start of a session: add a "What was done" bullet for each major action as you go
- When a finding changes something you believed before: update the relevant bullet, strike through the old assumption if worth preserving, note what corrected it
- At the end of a session: add open questions that need follow-up (either from data or the operational team)

### What belongs here
- Chronological log of work completed
- Key findings stated concisely (the "so what", not the full analysis)
- Corrections to prior beliefs — note explicitly what was revised and why
- Open questions that remain unanswered, grouped by who can answer them (data vs team)
- Pointers to where the detailed findings live in the knowledge bank

### What does NOT belong here
- Full analysis results or tables (those go in knowledge bank)
- Stable reference information that doesn't change day to day
- Code or notebook details

### Format
```markdown
# Session — <topic>
**Date**: YYYY-MM-DD

## What was done
- <bullet per major action, added as work proceeds>

## Key findings
- <short, decisive statements — the "so what">
- Corrections to prior beliefs: <old belief> → <new belief, data source>

## Open questions
<grouped by who can answer>

## Pointers
Full details in `knowledge_bank/<file>.md`.
```

---

## Knowledge bank (`knowledge_bank/`)

### When to create a new file
When a topic has enough stable, reference-worthy content that it warrants its own file. Typical triggers:
- A major finding that will be referenced repeatedly (e.g. zone structure, data quality)
- A decision that was made with reasoning worth preserving (e.g. forecasting approach choice)
- A plan that has phases and will be checked against progress

### When to update an existing file
- When data or new analysis **corrects** something written there — update in place, do not append
- When a phase in a plan is completed or revised
- When an open question gets answered — remove or resolve it

### Current files and what goes in each

| File | What it tracks |
|---|---|
| `plan_v0.md` | The overall forecasting approach: problem framing, architecture decisions, phased build plan, open design questions |
| `zone_info.md` | Everything about zone structure, operational config, data-verified behaviour, and forecasting implications per zone |

### Principles
- **Write to replace, not to append.** If something was wrong, fix the section. Do not add a "correction note" at the bottom — that makes the file unreliable as a reference.
- **Distinguish config from observed behaviour.** The zone config is often aspirational or stale. Always note where a fact comes from: config, orders data, or operational team.
- **Keep forecasting implications in the relevant file.** Every topic file should end with a "Forecasting implications" or "What this means for modelling" section so a reader doesn't have to infer the consequences.

---

## Project guide (`space_time_forecasting/agent.md`)

Update this when the **structure** of the project changes:
- New directory added
- New notebook or module created
- New knowledge bank file added (add a row to the knowledge bank table)
- New dependency added
- Conventions change

Do not put findings or analysis here — it is a structural map, not a content repository.

---

## Quick decision guide — where does this go?

| Situation | Action |
|---|---|
| Just ran an analysis, have a finding | Add to today's working session; if it corrects knowledge bank, update that too |
| Found something that contradicts a knowledge bank entry | Update the knowledge bank entry in place; note the correction in working session |
| Finished a phase of the plan | Update `plan_v0.md` to mark it done; note in working session |
| Got an answer from the operational team | Resolve the open question in working session; update knowledge bank with the confirmed fact |
| Added a new notebook or module | Update `agent.md` directory structure and relevant table |
| Starting a new day | Create `working_sessions/YYYY-MM-DD.md` from scratch; reread yesterday's open questions first |
