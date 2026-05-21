---
title: Risk Assessment & Reserve Management
created: 2026-05-18
updated: 2026-05-21
---

# Risk Assessment

Framework for **whether to commit to a high-stakes action**: a swap with
slippage, a PvP-style head-to-head, a governance vote where the wrong
choice burns reputation, a mint with a hard floor, a bridge with a long
finality window. The runtime entrypoint is
`DecisionEngine.should_execute_decision(resource_state, target_cfg)`.

The framework is **resource- and outcome-agnostic**. Operators tune the
thresholds in `config.thresholds` per target.

## Traffic-Light Heuristic

### Green (GO)

- `native_balance_pct` > `reserve_pct_warning * 2`  (comfortable buffer).
- A clear counter / chosen variant is available.
- Counterparty signal is legible.
- Recent operations trending success (`win_rate_recent_5 ≥ 0.6`).
- No anomalies from `WatcherAgent` in the last cycle.

### Yellow (CAUTION)

- `native_balance_pct` between `reserve_pct_warning` and 2× warning
  (limited runway).
- Counter is available but not perfect.
- Counterparty signal is partial / noisy.
- Recent outcomes flat.
- One anomaly logged but not critical.

### Red (STOP)

- `native_balance_pct < reserve_pct_critical` — one loss disables further
  decisions for the period.
- No clear counter / variant fits the resource state.
- Counterparty signal is missing / hidden / captcha.
- `consecutive_failures >= consecutive_failure_limit`.
- WatcherAgent flagged a critical anomaly (UI signature change, rate-limit,
  expired session).

## Reserve / Bankroll Management

Even on testnets, reserves matter for:

- Maintaining eligibility (e.g. reserve gate at 3-5%).
- Accumulating rewards (reward-rate scaling on reserve).
- Avoiding disqualification (sybil heuristics on near-zero reserves).

### Kelly-Style Gate

```python
def should_execute_decision(*,
                            win_probability: float,
                            reserve_pct:     float,
                            reserve_floor:   float,
                            loss_cost_pct:   float,
                            ev_threshold:    float = 0.10) -> bool:
    """Generic positive-EV + survival gate.

    win_probability: estimated probability of the favourable outcome.
    reserve_pct    : 0..1, current native reserve fraction.
    reserve_floor  : minimum reserve after worst case to remain operating.
    loss_cost_pct  : fraction of reserve burned on the unfavourable outcome.
    ev_threshold   : clearly positive EV required; rejects marginal calls.
    """
    survives = reserve_pct * (1 - loss_cost_pct) >= reserve_floor
    if not survives:
        return False
    ev = win_probability * 1.0 - (1 - win_probability) * loss_cost_pct
    return ev > ev_threshold
```

`reserve_floor`, `loss_cost_pct`, and `ev_threshold` come from the target
profile, **not** from this doc. The illustrative defaults in CAPY are
`reserve_floor=0.05`, `loss_cost_pct=0.10`, `ev_threshold=0.10`.

## Generic Risk Tiers

| Action category               | Risk   | Consequence of failure                      |
|-------------------------------|--------|---------------------------------------------|
| Cheapest workflow variant     | Min    | Lose entry cost, reduced reward.            |
| Highest workflow variant      | Low    | Lose entry cost, no drop.                   |
| Head-to-head (clear edge)     | Medium | Lose reserve fraction, counterparty grows.  |
| Head-to-head (unclear edge)   | High   | Lose reserve + counterparty strengthens.    |
| Burn / sell of asset          | Low    | Permanent, but capped to low-value items.   |
| New-target onboarding         | Time   | Time invested may yield nothing.            |
| Bridge / cross-chain          | Latency| Funds locked in finality window.            |
| Mint with hard floor          | Capital| Floor-bid cost burned.                      |
| Governance vote               | Reputation | Wrong vote burns reputation score.      |

The table is illustrative — operators add a row per high-stakes action that
their vertical exposes.

## Failure-Streak Protocol

```python
def handle_failure_streak(consecutive_failures, *, limit=3):
    if consecutive_failures >= limit:
        # Pause the decision cycle immediately.
        # Diagnose: was the meta countering us? Did the surface change?
        # Cool-down: switch to workflow-only for one full report period.
        # Review: counter map, variant pick weights, target signals.
        return "PAUSE_DECISION"
    if consecutive_failures >= limit - 1:
        return "CONSERVATIVE_ONLY"
    return "CONTINUE_NORMAL"
```

Wired into `StrategistAgent` via `should_execute_decision`.

## Recovery Strategy

When native reserve drops below comfortable:

1. **Stop the decision cycle** immediately.
2. **Workflow cycle only** (cheap variants, no high-stakes commits).
3. **Replenish**: claim faucets, harvest drops, sell low-value collectibles
   if `evaluate_drop` returns `SELL`.
4. **Wait for refill**: if no faucet is available, surface the blocker via
   communicator.
5. **Resume decisions** only when `native_balance_pct > reserve_pct_warning * 2`.

## Off-Limits

- No "PvP" / "PvE" / "gear" wording — those were micro.fun-specific.
  Replace with "decision" / "workflow" / "drop".
- No fixed numeric thresholds in source — every threshold reads from
  `target_cfg.thresholds.*`.
