---
name: CAPY Routing
version: 1.0.0
created: 2026-05-21
---

# Routing — how the orchestrator dispatches work

CAPY does **not** use a keyword-matched skill loader (that pattern
belongs to general-purpose assistants like SUPERAGENT). Instead, it
dispatches work in two layers:

1. **Static capability gate** — `main.py` reads
   `target.capabilities.*` and registers exactly the agents that are
   enabled for the active target. A `decision`-disabled target never
   even constructs a `StrategistAgent`.
2. **Scheduler-driven cycle** — APScheduler triggers cycle runners on
   the cadences in `config/schedule.yaml`. Each cycle runner asks its
   agent to do exactly one cycle, then logs the outcome.

## Cycle → agent mapping

| Cycle name (canonical) | Legacy alias | Agent | Default cadence |
|---|---|---|---|
| `health` | — | `WatcherAgent` | every 30 min |
| `workflow` | `pve` | `WorkerAgent` | every 4 h |
| `decision` | `pvp` | `StrategistAgent` | 08:00 / 20:00 UTC |
| `tasks` | `quest` | `CuratorAgent` | every 6 h |
| `engagement` | `social` | `CommunicatorAgent` | every 8 h |
| `report` | — | `CapyOrchestrator.run_report_cycle` | daily 00:00 UTC |
| `meta_review` | — | `MetaAnalyzer.weekly_review` | Sunday 00:00 UTC |

## Operator-triggered cycles (Telegram)

The Telegram interface accepts canonical commands and legacy aliases.
Each command runs exactly one cycle of the matching cycle runner.

| Command | Action |
|---|---|
| `/status` | system status + LLM budget |
| `/workflow`, `/pve` | trigger one workflow cycle |
| `/decision`, `/pvp` | trigger one decision cycle |
| `/tasks`, `/quest` | trigger one task sweep |
| `/engagement`, `/social` | trigger one engagement cycle |
| `/report` | send daily report |
| `/pause`, `/resume` | scheduler control |
| `/help` | list commands |

## R&D routing

Discovery / methodology work runs through
`src.research.methodology.MethodologyFinder`. It is not on the
scheduler — the operator calls
`MethodologyFinder.analyze_supplied_target(...)` when a new target is
being onboarded.

The R&D flow is documented in
`knowledge-base/archetypes/README.md` and the 12 archetype docs under
that folder.

## What CAPY does NOT do

- ❌ Keyword-matched skill loading
- ❌ Auto-onboarding new targets without operator approval
- ❌ Sending mainnet transactions
- ❌ Editing `agents/capy/AGENT.md` from inside a session (system
  prompt is immutable per session)
