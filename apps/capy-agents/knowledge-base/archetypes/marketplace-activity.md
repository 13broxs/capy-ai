---
archetype: marketplace-activity
created: 2026-05-21
---

# Archetype: `marketplace-activity`

## One-Sentence Definition

Reward is paid for **economic activity on a marketplace** — listings, bids,
fills, settlement, and asset rotation.

## Evidence Patterns

- An orderbook or AMM-style surface for NFTs / collectibles / tokens.
- "Trade $X to qualify", "list N items", "fill M orders".
- Reward tracks fills (successful settlement) more than browsing or
  cancelled orders.
- Sometimes weighted by unique counterparties or unique categories.

## Reward Signal

`f(filled_volume, unique_items, unique_counterparties, holding_period)` →
`market_reward`. Cancelled orders rarely count; listings without fills
sometimes count for liquidity provision.

## Executor Blueprint

1. Model the **listing → bid → fill** lifecycle. Pick the side (maker /
   taker) that earns the reward type.
2. Identify whether **volume**, **unique items**, or **fill completion**
   matters most. Each implies a different inventory strategy.
3. Separate **browsing events** (no reward weight) from **economically
   meaningful actions** (listings, bids, fills, transfers).
4. Manage capital lockup: listings tie up assets; bids tie up native
   tokens; fills move both.

## Risks

- **Capital lockup** in stale listings; can starve the workflow / decision
  cycles of native reserves.
- **Order expiry + fill randomness** — listings expire without fills, bids
  expire without takers.
- **Self-fills detected** as wash trading and discarded from reward
  calculations.
- **Price-drift losses** — listing below floor to guarantee fills slowly
  bleeds notional.

## Cheapest Validation Checks

- Benchmark the **minimum viable listing/bid cycle** that registers.
- Verify whether **cancelled orders** count toward the reward (they usually
  don't).
- Check whether the reward depends on **fill completion** or on **raw
  activity**.

## Target Profile Hints

```yaml
chain_family: evm
pages:
  home:  https://market.example.com
  tasks: https://market.example.com/orders
activities:
  workflow:
    variants:
      list_cheap:   { cost: 0.001, difficulty: 1, reward_avg: 0.5 }
      bid_aggressive:{cost: 0.005, difficulty: 3, reward_avg: 2.0 }
  drop:
    slots: [item]
    rarity_floor_store: 2
    rarity_floor_sell:  3
thresholds:
  reserve_pct_floor: 0.30                       # keep capital for bids
```

## Related Archetypes

- Often co-occurs with `transaction-volume` (fills count as volume) and
  `collectible-progression` (acquired items become inventory).
