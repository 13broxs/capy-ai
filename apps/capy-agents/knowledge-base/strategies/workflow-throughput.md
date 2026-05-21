---
title: Workflow Throughput (Action Prioritisation)
created: 2026-05-18
updated: 2026-05-21
---

# Workflow Throughput

How CAPY decides **which actions to run and in what order** to maximise the
reward each target hands back per unit of operator time and capital.

The framework is a **scoring policy** layered on top of the priority matrix
declared in the active target profile. Operators describe their actions; the
engine picks the order.

## Priority Score

Rank candidate actions by:

```
score = (reward_value * success_probability * fit_bonus)  /  (time_cost + capital_cost)
```

- `reward_value` — what the target hands back (points, native drops, NFT
  spots, reputation bumps). Operator units, not normalised.
- `success_probability` — recent win rate against this action.
- `fit_bonus` — multiplier when the action matches the *currently dominant
  archetype* (see `knowledge-base/archetypes/`).
- `time_cost` — minutes the agent stays on-target.
- `capital_cost` — gas / token spend per execution.

The runtime implementation lives in `DecisionEngine.score_options`.

## Action Categories (illustrative)

| Priority | Action category                  | Time cost   | Reward unit   | Frequency cap  |
|----------|----------------------------------|-------------|---------------|-----------------|
| 1        | Daily workflow streak             | 5–10 m      | Points/XP     | once per UTC day |
| 2        | Daily decision streak             | 10–15 m     | Points/XP     | once per UTC day |
| 3        | Repeatable workflow (extra runs)  | 5–15 m each | Points + drops| `cap.workflow` |
| 4        | Engagement tasks                  | 2–5 m       | Points        | `cap.engagement` |
| 5        | Milestone completion              | varies      | Large one-shot| one-time         |
| 6        | Higher-stake decision             | 15 m        | Points + drain| 2× / UTC day     |
| 7        | Drop / inventory optimisation     | 5 m         | Stat / asset  | post-drop        |
| 8        | Standings climbing                | cumulative  | NFT / WL spot | end goal         |

The categories are placeholders — the *real* category list comes from
`target_cfg.activities` and operator notes. The matrix is a **mental model**,
not a config.

## Reward-per-Hour Optimisation

```python
def reward_per_hour(variant, *, win_rate, minutes_per_run):
    """Generic, cost-aware EV for a single workflow variant."""
    expected_reward = win_rate * variant["reward_win"] + (1 - win_rate) * variant["reward_loss"]
    runs_per_hour   = 60.0 / max(minutes_per_run, 0.001)
    capital_drag    = variant.get("cost", 0) * runs_per_hour
    return expected_reward * runs_per_hour - capital_drag
```

Pick the variant with the highest `reward_per_hour` that's still affordable
(passes `select_workflow_variant`'s `cost * 3 <= reserve` check).

## Task Sweep Priority

### Daily

- **Must complete** — workflow + decision streak tasks (they feed milestone
  tasks).
- **Should complete** — engagement tasks (low effort, compound).
- **Timing** — sweep early in the UTC day; leaves a buffer for retry.

### Milestone (one-time)

- Read distance to the next milestone every cycle.
- If `1-2` actions remaining → prioritise the milestone over fresh runs.
- For long-tail milestones → steady progress, don't burst capital.

### Account-Linking (one-time)

- Link off-target identity once → unlock daily engagement tasks.
- Join the operator-owned channel once → unlock community tasks.
- Submit referral entry once → unlock referral payouts.

## Standings Strategy

| Phase            | Goal                                  | Bias                                       |
|------------------|---------------------------------------|--------------------------------------------|
| Short-term climb | Maximise reward/day.                  | Hit every cycle; accept marginal-EV risks. |
| Maintain         | Stay in reward tier.                  | Consistency over burst; cut high-stake risk.|
| Endgame          | Secure reward tier before snapshot.   | Workflow-only; cut all marginal decisions. |
| Borderline       | Climb past cut-line.                  | Push harder; raise daily decision cap.     |

## Multi-Target Portfolio

When the operator runs **several targets** in parallel (which CAPY supports —
that's the whole point of the v3 rewrite), allocate operator time by
reward-per-time score:

```python
def allocate_time(targets, *, budget_minutes):
    scored = []
    for t in targets:
        score = (t.reward_value
                 * t.success_probability
                 * t.competitive_edge) / max(t.minutes_per_day, 1)
        scored.append((t, score))
    scored.sort(key=lambda x: x[1], reverse=True)

    plan = []
    remaining = budget_minutes
    for t, _ in scored:
        if remaining <= 0:
            break
        slice_mins = min(t.minutes_per_day, remaining)
        plan.append((t, slice_mins))
        remaining -= slice_mins
    return plan
```

CAPY runs each target in its own daemon process with its own SQLite memory —
the portfolio function above sits in `CapyOrchestrator` and adjusts the
schedule weights, not the per-target logic.

## Compound Effects

Every reward surface CAPY supports has at least one compounding loop. Recognise
yours and lean into it.

- **Workflow → asset → variant uplift → more reward.**
- **Decision wins → reputation → matched against stronger pools → more reward
  (in head-to-head verticals) OR matched against safer pools (in
  reputation-gated verticals).**
- **Tasks → points → standings tier → end-of-cycle drop.**
- **Early entry → seniority discount or stat lead → easier matchups.**

> **Key insight**: nearly every target rewards consistency over burst. Start
> early, be consistent, *never* miss cycles.

## Off-Limits

- No vertical-specific examples in source. The matrix above is illustrative
  only.
- No PvE/PvP/zone/gear vocabulary — those were micro.fun residue.
- No assumption that "testnet = free" (some verticals charge real value even
  on testnets). Use `capital_cost` honestly.
