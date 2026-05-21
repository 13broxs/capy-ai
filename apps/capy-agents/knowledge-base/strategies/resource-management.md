---
title: Resource Management (Cross-Target)
created: 2026-05-18
updated: 2026-05-21
---

# Resource Management

Universal patterns for managing **any time-gated resource** the active target
exposes: action quotas, cooldowns, gas balances, daily caps, governance epoch
slots, rate-limit budgets, API tokens, faucet replenishment windows.

This replaces the v2 `energy-optimization` doc; "energy" was a game-loop
specific framing. The pattern itself generalises to every vertical CAPY
targets.

## Core Principle

**Resources expire — usage compounds.** Each unused unit per cycle bleeds into
a missed window. Cross-target observation: agents that hit ≥95% of their
allocated unit budget per period outperform agents that hit ≤80% by
2-3× in any reward-driven surface.

If the target gives you 6 action units / day on a timer, use all 6.
If the target gives you N votes per epoch, cast all N before snapshot.
If the target gives you K faucet claims per week, claim K - 1 (leave 1 for
emergency replenishment).

## Scheduling Templates

### Fixed Interval (e.g. one unit per 4h)

```python
def regen_schedule(*, regen_hours, max_units, anchor_utc=None):
    """Schedule one execution per regen window."""
    interval     = timedelta(hours=regen_hours)
    per_day      = 24 // regen_hours
    anchor       = anchor_utc or datetime.utcnow().replace(hour=0, minute=0, second=0, microsecond=0)

    schedule = []
    for i in range(per_day):
        run_at = anchor + interval * i
        schedule.append({
            "ideal":         run_at,
            "window_start":  run_at - timedelta(minutes=15),
            "window_end":    run_at + timedelta(minutes=15),
        })
    return schedule
```

### Burst Cooldown (e.g. N units, then wait X hours)

```python
def burst_schedule(*, units_per_burst, cooldown_hours):
    """Fire every available unit, then sleep until the next cooldown opens.

    Easier to reason about than fixed-interval, but only safe when the
    operator can be available during burst windows or when the agent has
    fully autonomous credentials."""
    return [{
        "burst_size":   units_per_burst,
        "next_burst":   timedelta(hours=cooldown_hours),
    }]
```

### Daily Cap

```python
def daily_cap_schedule(*, cap_per_utc_day, spread="even"):
    """Spread `cap_per_utc_day` evenly across the UTC day, or load-front."""
    if spread == "even":
        gap = timedelta(hours=24) / cap_per_utc_day
        return [datetime.utcnow().replace(hour=0, minute=0) + gap * i
                for i in range(cap_per_utc_day)]
    return [datetime.utcnow().replace(hour=h, minute=0)
            for h in range(min(cap_per_utc_day, 24))]
```

### Event-Triggered

```python
async def event_loop(*, subscriber, handler):
    """For targets where work appears unpredictably (governance proposal,
    new mint window, marketplace listing)."""
    async for event in subscriber:
        await handler(event)
```

## Anti-Waste Mechanisms

1. **Alarm system**: emit a `pre_reset` notification 15 min before the cap
   refreshes. Prevents over-flowing the next bucket.
2. **Auto-queue**: if the runtime can't execute manually (operator paused),
   queue the action for the next allowed window instead of dropping it.
3. **Flexible timing**: a ±15 min execution window beats a deterministic
   clock — both for anti-detection and for surviving brief outages.
4. **Crash recovery**: on restart, the agent first reads
   `MemoryBackend.get_latest_resource_state` and reconciles missed windows.
5. **Timezone awareness**: store schedules in UTC; convert to operator's
   timezone for the daily report only.

## Efficiency Metric

```python
efficiency = units_used / units_generated_in_period
# target: >0.95
# warn:   <0.80   (WatcherAgent emits "resource_waste_detected")
```

The metric is generic; it applies to action quotas, gas spend vs. faucet
replenishment, votes cast vs. eligible, etc.

## Cross-Vertical Application

| Resource Pattern        | Strategy                                                             |
|-------------------------|----------------------------------------------------------------------|
| Fixed regen (4h)        | Schedule every 4h; daemon wakes for each.                            |
| Daily cap (N/day)       | Spread across day for even load + anti-detection.                    |
| Burst + cooldown        | Immediate burst, sleep until next window, repeat.                    |
| Event-triggered         | Subscribe to events, react inside SLA.                               |
| No quota (unlimited)    | Self-impose a rate limit; unlimited surfaces still rate-limit users. |
| Epoch / snapshot block  | Schedule N hours **before** snapshot, never after.                   |
| Gas budget              | Pre-claim faucet when reserve < `gas_critical * 2`.                  |
| Per-API quota           | Track via `ModelRouter.budget_tracker`; fall through providers.      |

## Off-Limits

- No vertical-specific names (`energy`, `stamina`, `vit`, "PvE runs").
- No hard-coded interval values — every number in this doc is illustrative
  and lives behind `target_cfg.activities.workflow.cadence` / `target_cfg.
  thresholds.*` in real deployments.
