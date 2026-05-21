---
title: Decision Framing (Counter-Pick / Option Scoring)
created: 2026-05-18
updated: 2026-05-21
---

# Decision Framing

## Purpose

Generic framework for **picking one option from many** when each option has a
counterparty (an opponent, a market, a vote, a route). Applies to any
high-stakes branch the agent has to commit to: choose a swap route, select a
counter-vote in governance, pick a workflow variant, take a counter-build in
PvP, decide which bid to place on a marketplace.

The runtime implementation lives in `DecisionEngine.select_counter` /
`select_workflow_variant` / `score_options`. This doc is the **reasoning
template**.

## Rock-Paper-Scissors Template

Many competitive surfaces collapse onto an RPS-like map: each option beats
some subset of options and loses to others. The decision is:

1. **Identify** the counterparty's likely option.
2. **Look up** the counter to that option.
3. **Pick** the counter — unless the counterparty's distribution is
   *balanced*, in which case play your own strongest option.

```python
def select_counter(opponent_signal, counter_map, balanced_threshold=0.15):
    """
    counter_map: domain-supplied dict, e.g. {a: b, b: c, c: a}.
    opponent_signal: numeric scores per option (read from UI / RPC / API).
    """
    primary = max(opponent_signal, key=opponent_signal.get)

    values = list(opponent_signal.values())
    avg = sum(values) / len(values)
    spread = max(values) - min(values)
    if spread < avg * balanced_threshold:
        return "OWN_HIGHEST"               # caller picks own strongest option

    return counter_map.get(primary, "OWN_HIGHEST")
```

`counter_map` is **always supplied by the target profile**
(`activities.decision.counters`). It is never hardcoded in source. Example
counter-maps for different verticals:

| Vertical             | counter_map (illustrative)             |
|----------------------|-----------------------------------------|
| Stat-RPG combat      | `{agi: int, str: agi, vit: str, int: vit}` |
| Governance vote      | `{yes: no, no: yes, abstain: yes}`     |
| DEX route            | `{aggregatorA: aggregatorB, aggregatorB: directPool, directPool: aggregatorA}` |
| Marketplace ladder   | `{floorBid: 1.05x_floor, ceilingAsk: floor+lowballSpread, midSpread: floor}` |
| Workflow variants    | `{cheap: balanced, balanced: best, best: cheap}` |

The vocabulary doesn't matter — the algorithm only cares about the dict.

## Pre-Decision Checklist

Before locking the chosen option:

1. Read the counterparty's primary signal (highest stat, dominant vote,
   thickest book, fattest TVL pool — *whatever the surface exposes*).
2. Confirm the signal is **legible** (not noisy, not behind a captcha,
   recent).
3. Check `memory.get_recent_outcomes()` against this counterparty — if you've
   lost to them before, downweight the textbook counter.
4. Confirm `should_execute_decision(resource_state, target_cfg)` is True
   (reserve, failure streak, daily cap).
5. Re-check the counter-map from the target profile (operators tune it).
6. Lock the chosen option **before the surface's deadline** (queue timer,
   epoch close, snapshot block).

## Meta-Shift Detection

```python
def detect_meta_shift(recent_outcomes, lookback_days=7, concentration_threshold=0.40):
    """
    If a single primary signal dominates >threshold of the last week's
    counterparties, the meta is concentrated and a counter is favoured.
    """
    from collections import Counter
    dist = Counter(o.opponent_primary for o in recent_outcomes
                   if (utcnow() - o.timestamp).days <= lookback_days)
    total = sum(dist.values())
    if not total:
        return {"meta": "no_data"}
    pcts = {k: v / total for k, v in dist.items()}
    dominant = max(pcts, key=pcts.get)
    if pcts[dominant] >= concentration_threshold:
        return {
            "meta": "concentrated",
            "dominant": dominant,
            "counter": dominant,           # caller looks up in counter_map
            "recommendation": f"Prioritise counter to '{dominant}'.",
        }
    return {"meta": "diverse", "recommendation": "Play own strongest option."}
```

## Adaptation Cycles

```
Window 1: observe meta → identify dominant counterparty signal.
Window 2: counter dominant → climb whatever metric the target rewards.
Window 3: counterparties adapt → detect shift → re-counter.
Window 4: stabilise at equilibrium OR new cycle.
```

These windows can be days, epochs, swap-volume bins, or governance terms —
the framework doesn't care.

## Cross-Vertical Principles

1. **Never mirror the popular option** — mirrors collapse to coin flips.
2. **Counter the counter** — when counterparties learn to counter you, go a
   level deeper.
3. **Mix randomly** when meta is illegible — pure deterministic play gets
   read.
4. **Information advantage matters more than raw skill** — pay the cost of
   inspecting counterparties before committing.
5. **Profile-tuned weights beat universal heuristics** — operators should
   keep counter_map and balanced_threshold per-target.

## Off-Limits

- No stat names (`vit/str/agi/int`) baked into the code path. Stat names live
  only in `target_cfg.activities.decision.stat_names`.
- No reference to PvE, PvP, gear slots, zones, bosses, "agent wallet" — those
  are micro.fun residue and have been removed.
