---
archetype: collectible-progression
created: 2026-05-21
---

# Archetype: `collectible-progression`

## One-Sentence Definition

Reward flows from **unlocking collectibles** — badges, NFTs, milestone
items, achievement medals — that gate downstream rewards or carry intrinsic
value.

## Evidence Patterns

- Visible inventory of badges / NFTs / achievements per user.
- A clear unlock path (badge B requires badge A + action X).
- Rarity tiers and rarity-aware drop tables.
- Collectibles sometimes act as multipliers in other archetypes (e.g.
  "holding badge X gives 2× points in workflow loops").

## Reward Signal

`f(collected_set, rarity_distribution, unlock_path_progress)` →
`progression_reward`. Some collectibles are pure cosmetics, but many gate
higher-EV tasks.

## Executor Blueprint

1. Map the **collectible unlock path** end-to-end. Some badges unlock
   others; missing a prerequisite stalls the whole tree.
2. Identify whether collectibles are **cosmetic** or **functional**
   (unlock higher-EV tasks, multipliers, governance rights).
3. Determine **drop probability** per workflow variant; use
   `evaluate_drop` to decide EQUIP / STORE / BURN / SELL on each drop.
4. Track **set completion** vs. **set bonus** rewards — they have very
   different optimal strategies (broad vs. deep).

## Risks

- **Rare-drop randomness** can stall progression for days without obvious
  cause; budget for streak management.
- **Hidden prerequisite chains** — some badges silently require a
  long-tail action elsewhere in the protocol.
- **Capital lockup** in held collectibles that the operator might prefer
  to sell.
- **Marketplace illiquidity** for the "SELL" path of `evaluate_drop`.

## Cheapest Validation Checks

- Trace **one** collectible path end-to-end (smallest cost, fastest
  unlock).
- Check whether collectibles **unlock new quests or tiers** vs. being
  pure cosmetics.

## Target Profile Hints

```yaml
activities:
  drop:
    slots: [badge, nft, milestone]
    rarity_floor_store: 3
    rarity_floor_sell:  4
  tasks:
    priorities:
      - { match: ".*unlock.*", priority: 2, reason: "Progresses the tree." }
      - { match: ".*claim.*badge.*", priority: 3, reason: "Forfeits on expiry." }
```

## Related Archetypes

- Frequently layered with `gameplay-progression` (drops come from loops)
  and `points-farming` (badges multiply points).
