---
archetype: competitive-grind
created: 2026-05-21
---

# Archetype: `competitive-grind`

## One-Sentence Definition

Reward is paid to the **highest score on a leaderboard before a snapshot
block / season close**. Volume matters only in service of rank.

## Evidence Patterns

- Public leaderboard endpoint, refreshed on a fixed cadence.
- Explicit "season", "snapshot", "epoch", or "placement" language in
  marketing copy.
- Reward distribution tiers tied to rank brackets (top-100, top-1000, top
  10%).
- Per-action score deltas are observable (you can see your own rank move).

## Reward Signal

`rank_at_snapshot` → `reward_tier(rank)` mapping. Scoring formula is usually
sum of activity-weighted contributions over the season.

## Executor Blueprint

1. Map the scoring formula and the snapshot cadence first; everything else
   follows.
2. Identify the highest-EV repeatable loop (highest score delta per
   minute + per native unit).
3. Track timing windows: avoid late entries that miss snapshot; avoid early
   peaks that get countered.
4. Capture rank twice (pre-cycle, post-cycle) every cycle to measure EV.

## Risks

- **Late-snapshot sniping.** Operators with bigger budgets enter in the
  final hour and overtake.
- **Anti-bot scrutiny** on repetitive grinding loops; mitigate via
  `knowledge-base/patterns/anti-detection.md`.
- **Tier cliffs**: marginal extra score above the cut-line yields no extra
  reward.

## Cheapest Validation Checks

- Capture the leaderboard before and after one cycle; confirm delta.
- Measure score delta per activity type.
- Verify whether the snapshot rewards **placement** vs. **volume** — these
  produce very different optimal strategies.

## Target Profile Hints

```yaml
activities:
  workflow:
    variants:
      score_efficient:  { cost: 50,  difficulty: 2, reward_avg: 35 }
      score_aggressive: { cost: 200, difficulty: 4, reward_avg: 120 }
  decision:
    counters:                           # operator-supplied
      defenderA: attackerB
      attackerB: defenderA
thresholds:
  reserve_pct_floor: 0.10               # never go below 10% — rank protection
```

## Related Archetypes

- Often co-occurs with `points-farming` (where points are the score input)
  and `marketplace-activity` (where assets influence score).
