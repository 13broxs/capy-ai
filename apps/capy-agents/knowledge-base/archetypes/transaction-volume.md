---
archetype: transaction-volume
created: 2026-05-21
---

# Archetype: `transaction-volume`

## One-Sentence Definition

Reward is paid for **on-chain interaction volume** — swaps, bridges, loans,
liquidity provision, vault deposits, repeated contract calls.

## Evidence Patterns

- Eligibility tied to a chain or set of contracts.
- "Trade $X to qualify", "use N unique contracts", "deposit and hold".
- Reward weight increases with volume up to a cap.
- Sometimes weighted by **unique active days** rather than raw value.

## Reward Signal

`f(notional, unique_contracts, unique_days, deposit_duration)` →
`reward_score`. Different programmes weight these differently — figure out
which matter before grinding.

## Executor Blueprint

1. **Identify the cheapest contract interaction set** that satisfies the
   eligibility formula. Usually: low-slippage stablecoin swap, small-value
   bridge round-trip, or a vault deposit + immediate withdraw.
2. Measure whether **unique contracts** or **repeated volume** dominates;
   they require very different strategies (breadth vs. depth).
3. Sequence executor tasks to **minimise gas + bridge churn** — bundle
   actions on the same chain, then jump.
4. Track **balance lockup** requirements: some programmes require the
   balance to remain deposited until snapshot.

## Risks

- **Gas bleed** — repeated tx that yield marginal weight can burn more in
  gas than they earn.
- **Anti-sybil heuristics** on repetitive tx patterns (same amount, same
  spacing, same contracts).
- **Snapshot blackouts** — withdrawals before the eligibility snapshot
  invalidate the position.

## Cheapest Validation Checks

- Benchmark the **minimum viable tx bundle** that registers.
- Verify eligibility for **unique days** vs. **unique contracts**.
- Check whether the balance must remain deposited until snapshot.

## Target Profile Hints

```yaml
chain_family: evm
networks:
  base-mainnet:
    chain_id: 8453
    rpc_urls: [...]
activities:
  workflow:
    variants:
      stable_swap:  { cost: 0.002, difficulty: 1, reward_avg: 1.0 }
      lp_deposit:   { cost: 0.005, difficulty: 2, reward_avg: 3.0 }
  decision:                                       # which path on which day
    stat_names: [stable_route, lp_route, lending_route]
    counters: {stable_route: lp_route, lp_route: lending_route, lending_route: stable_route}
thresholds:
  gas_critical: 0.01
  reserve_pct_floor: 0.20                          # protect bridging capital
```

## Related Archetypes

- Often co-occurs with `points-farming` (volume earns points) and
  `marketplace-activity` (orderbook fills count as volume).
