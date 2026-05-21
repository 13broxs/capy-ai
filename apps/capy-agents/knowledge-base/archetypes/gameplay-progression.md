---
archetype: gameplay-progression
created: 2026-05-21
---

# Archetype: `gameplay-progression`

## One-Sentence Definition

Reward flows from a **loop-based action unit** (energy / stamina / charges)
backed by a stateful UI that the agent must walk: lobby → action → reward →
upgrade.

## Evidence Patterns

- Energy / stamina / charges counter visible somewhere on the surface.
- Discrete "matches", "runs", "raids", or scene transitions.
- Inventory or loadout state that influences expected reward.
- Cost-to-action ratio is non-trivial — not every variant is affordable.
- Wallet pop-ups appear inside the loop, not just at session boundaries.

## Reward Signal

Reward per loop iteration = `f(loadout_state, action_choice, rng_seed)`.
Aggregated across loops, this manifests as **rank / XP / collectibles**.

## Executor Blueprint

1. **Model the loop** end-to-end first: lobby → action selection → execution
   → resolution → reward extraction → upgrade decision.
2. Discover **stateful surfaces**: energy regen rule, loadout slots,
   inventory limits, cooldowns.
3. Separate **deterministic flows** (always click X before Y) from
   **tactic-dependent decisions** (counter-pick, drop disposition). The
   former goes into the workflow runner; the latter goes into
   `DecisionEngine`.
4. Identify each **wallet-signing moment** so the operator can pre-approve
   tokens and avoid mid-loop popups.

## Risks

- **UI state explosion** — every scene transition is a new selector surface.
- **Combat / decision logic** may require per-scene selectors that drift
  on every front-end deploy.
- **Wallet popups mid-run** — a missed approval freezes the loop.
- **Loadout drift** — buying / equipping the wrong asset cascades into
  weaker future runs.

## Cheapest Validation Checks

- Record **every scene transition** in one full run; build a state machine.
- List every wallet-signing moment plus its cost gate.
- Measure energy consumption per run, regen rules, and failure penalties.

## Target Profile Hints

```yaml
activities:
  workflow:
    variants:
      cheap_loop:  { cost: 70,  difficulty: 1, reward_avg: 30,  steps: 3 }
      mid_loop:    { cost: 270, difficulty: 3, reward_avg: 65,  steps: 4 }
      high_loop:   { cost: 1000,difficulty: 6, reward_avg: 160, steps: 5 }
  decision:
    stat_names: [...]                     # operator-supplied
    counters:   {...}                     # operator-supplied
  drop:
    slots: [head, body, weapon]
    rarity_floor_store: 3
    rarity_floor_sell:  4
```

## Related Archetypes

- Often co-occurs with `competitive-grind` (loops feed a leaderboard) and
  `collectible-progression` (drops are the inventory feedstock).
