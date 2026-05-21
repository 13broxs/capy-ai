---
archetype: points-farming
created: 2026-05-21
---

# Archetype: `points-farming`

## One-Sentence Definition

Reward is paid as **cumulative points** earned through many cheap, repeatable
actions; the points are usually convertible to a final asset at season end.

## Evidence Patterns

- "Points", "XP", "missions", "quests", or "earn" framing in the surface.
- A dashboard showing accrued points per user.
- Per-action point values published in docs.
- Daily / weekly resets on a subset of actions.
- One-shot tasks (link account, follow channel) that gate later daily ones.

## Reward Signal

`points_balance_at_close` → `reward_value`. Sometimes a multiplier applies
based on referrals, holdings, or tier badges — all of these are observable.

## Executor Blueprint

1. **Enumerate** every repeatable mission and claim action; build a daily
   "must-do" matrix.
2. Separate **passive accrual** from **claim-gated** steps (some points
   require a manual claim within a window; missing the window forfeits
   them).
3. Find caps, cooldowns, and the cheapest daily route through the matrix.
4. Time-shift expensive actions to **after** cheap ones so failure of a
   capital-heavy action doesn't waste daily budget on a streak you already
   broke.

## Risks

- **Hidden daily caps** in the backend that aren't surfaced in the UI.
- **Async crediting** — points may post minutes/hours after the action,
  fooling the agent into thinking the action failed.
- **Multiplier dependencies** — without the right badge / referral / holding,
  the same action pays half as many points.
- **Linkability** between repeated identical actions; mitigate via
  anti-detection patterns.

## Cheapest Validation Checks

- Run one low-cost mission and measure the point posting latency.
- Document daily / weekly reset boundaries (UTC vs. local).
- Identify whether tasks **stack** (do them in any order) or must be
  **claimed immediately** (or they expire).

## Target Profile Hints

```yaml
activities:
  workflow:
    variants:
      cheap_daily: { cost: 0,   difficulty: 1, reward_avg: 5  }    # check-in
      heavy_daily: { cost: 50,  difficulty: 3, reward_avg: 25 }    # swap-for-points
  tasks:
    priorities:
      - { match: ".*daily.*check.?in.*", priority: 1, reason: "Cheap streak input." }
      - { match: ".*claim.*",            priority: 2, reason: "Forfeits on expiry." }
```

## Related Archetypes

- Often combined with `competitive-grind` (points are the score input) and
  `referral-loop` (referrals are a multiplier).
