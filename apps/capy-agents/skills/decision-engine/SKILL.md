---
name: decision-engine
version: 1.0.0
agent: capy
triggers: [before_workflow, before_decision, drop_received, milestone_reached, meta_review]
tools: []
autonomy: auto
---

# Decision Engine Skill

## Purpose

Pure decision-making logic. Maps `(target_cfg, resource_state, memory)` →
**which variant**, **which counter**, **execute or skip**, **what to do with a
drop**, **which trait/option to take**, **how the meta is trending**. No I/O,
no browser, no wallet, no LLM calls — *just* deterministic policy.

This is the engine `WorkerAgent` and `StrategistAgent` consult on every cycle.

## Canonical Capabilities

| Method | Replaces | Purpose |
|---|---|---|
| `select_workflow_variant(state, target_cfg)` | `select_zone` | Choose best `activities.workflow.variants.*`. |
| `select_counter(opponent_signal, target_cfg)` | `select_combat_class` | Counter-pick from `decision.counters`. |
| `should_execute_decision(state, target_cfg)` | `should_pvp` | Risk/budget gate for a high-stakes action. |
| `evaluate_drop(item, current, target_cfg)` | `evaluate_gear` | EQUIP / STORE / BURN / SELL / IGNORE. |
| `score_options(options, weights)` | — | Generic weighted scoring (for menu picks). |
| `calculate_ev(outcomes)` | — | Expected-value estimator with explicit probabilities. |
| `select_trait(options, build_path)` | — | Pick a single option from an N-way milestone branch. |
| `meta_review(daily_reports)` | — | Trend analysis over the last N reports. |

All legacy method names (`select_zone`, `select_combat_class`, `should_pvp`,
`evaluate_gear`) survive as **deprecated aliases** so target profiles built
during the previous iteration keep working.

## Inputs

### `target_cfg` — the only domain coupling

The engine reads exclusively from these keys; everything else is operator
metadata. Missing keys fall through to a safe domain-neutral default.

```yaml
activities:
  workflow:
    variants:
      cheap:   { cost: 70,  difficulty: 1, reward_avg: 30 }
      balanced:{ cost: 270, difficulty: 3, reward_avg: 65 }
      best:    { cost: 1000,difficulty: 6, reward_avg: 160 }

  decision:
    stat_names: [vit, str, agi, int]      # OR [yes, no, abstain] for governance, etc.
    counters:                              # rock-paper-scissors map
      agi: int
      str: agi
      vit: str
      int: vit

  drop:
    slots: [head, body, weapon]           # OR [badge, nft, coupon, points]
    rarity_floor_store: 3
    rarity_floor_sell: 4

thresholds:
  reserve_pct_floor:          0.08         # below → block all decisions
  consecutive_failure_limit:  3            # streak → cool down
  daily_decision_cap:         4            # ceiling per UTC day
  balanced_spread_pct:        0.15         # opponent considered "balanced" if max-min < avg*0.15
```

### `resource_state` — the only memory coupling

A normalised snapshot returned by `MemoryBackend.get_latest_resource_state`:

```python
{
  "native_balance":         Decimal("0.42"),
  "native_balance_pct":     0.21,           # 0..1, native / target_native_reserve
  "secondary_balances":     {"usdc": Decimal("12.0")},
  "consecutive_failures":   1,
  "decisions_today":        2,
  "open_obligations":       ["daily_decision_quest_incomplete"],
  "stress":                 0,
  "level":                  4,
}
```

## Reference Implementation Sketch

```python
class DecisionEngine:
    """Pure policy. The only place hardcoded numbers live is DEFAULTS."""

    DEFAULTS = {
        "reserve_pct_floor":         0.08,
        "consecutive_failure_limit": 3,
        "daily_decision_cap":        4,
        "balanced_spread_pct":       0.15,
        "rarity_floor_store":        3,
        "rarity_floor_sell":         4,
    }

    def __init__(self, memory):
        self.memory = memory

    # ---- workflow variant pick ---------------------------------------------

    def select_workflow_variant(self, *, resource_state, target_cfg) -> str:
        variants = (target_cfg.get("activities", {})
                              .get("workflow", {})
                              .get("variants", {}))
        if not variants:
            return "default"

        reserve = float(resource_state.get("native_balance_pct", 0))
        stress  = int(resource_state.get("stress", 0))
        level   = int(resource_state.get("level", 1))

        affordable = {
            name: v for name, v in variants.items()
            if v.get("cost", 0) * 3 <= float(resource_state.get("native_balance", 0))
        }
        if not affordable:
            return self._cheapest(variants)

        if stress >= 2:
            return min(affordable, key=lambda v: affordable[v].get("difficulty", 99))

        best, best_score = None, -1
        for name, v in affordable.items():
            if v.get("difficulty", 99) > level + 2:
                continue
            win_rate = self.memory.get_variant_win_rate(name) or 0.7
            score    = (v.get("reward_avg", 0) * win_rate) / max(v.get("cost", 1), 1)
            if score > best_score:
                best, best_score = name, score
        return best or self._cheapest(variants)

    # ---- counter-pick -------------------------------------------------------

    def select_counter(self, *, opponent_signal, target_cfg) -> str:
        decision_cfg = target_cfg.get("activities", {}).get("decision", {})
        counters      = {k.lower(): v for k, v in (decision_cfg.get("counters", {}) or {}).items()}
        stat_names    = [s.lower() for s in decision_cfg.get("stat_names", [])]
        if not opponent_signal or not counters or not stat_names:
            return self._self_strongest(target_cfg)

        vals = {k.lower(): v for k, v in opponent_signal.items()
                if k.lower() in stat_names and v is not None}
        if not vals:
            return self._self_strongest(target_cfg)

        primary = max(vals, key=vals.get)
        avg     = sum(vals.values()) / len(vals)
        spread  = max(vals.values()) - min(vals.values())
        if spread < avg * self._t(target_cfg, "balanced_spread_pct"):
            return self._self_strongest(target_cfg)

        return counters.get(primary, self._self_strongest(target_cfg))

    # ---- gate ---------------------------------------------------------------

    def should_execute_decision(self, *, resource_state, target_cfg) -> bool:
        cap        = self._t(target_cfg, "daily_decision_cap")
        floor      = self._t(target_cfg, "reserve_pct_floor")
        fail_limit = self._t(target_cfg, "consecutive_failure_limit")

        if resource_state.get("native_balance_pct", 0) < floor:                return False
        if resource_state.get("consecutive_failures", 0) >= fail_limit:        return False
        if resource_state.get("decisions_today", 0) >= cap:                    return False

        score = 0
        if resource_state.get("native_balance_pct", 0) > floor * 2:            score += 2
        if resource_state.get("consecutive_failures", 0) == 0:                  score += 1
        if "daily_decision_quest_incomplete" in resource_state.get("open_obligations", []):
            score += 3
        return score >= 2

    # ---- drop handling ------------------------------------------------------

    def evaluate_drop(self, *, drop, current_equipped, target_cfg) -> str:
        slot = drop.get("slot")
        current = (current_equipped or {}).get(slot)
        if current is None:
            return "EQUIP"

        new_value = drop.get("stat_value", drop.get("tier", 0))
        cur_value = current.get("stat_value", current.get("tier", 0))
        if new_value > cur_value:
            return "EQUIP"

        rarity = drop.get("rarity", 1)
        if rarity <= self._t(target_cfg, "rarity_floor_store") - 1:
            return "BURN"
        if rarity <= self._t(target_cfg, "rarity_floor_store"):
            return "STORE"
        if rarity <= self._t(target_cfg, "rarity_floor_sell"):
            return "SELL"
        return "STORE"

    # ---- generic helpers ----------------------------------------------------

    def score_options(self, options: list[dict], weights: dict[str, float]) -> dict:
        ranked = sorted(
            options,
            key=lambda o: sum(weights.get(k, 0) * float(o.get(k, 0)) for k in weights),
            reverse=True,
        )
        return ranked[0] if ranked else {}

    def calculate_ev(self, outcomes: list[dict]) -> float:
        return sum(float(o.get("probability", 0)) * float(o.get("value", 0))
                   for o in outcomes)

    def select_trait(self, options: list[dict], build_path: str) -> dict:
        weights = self.memory.get_build_weights(build_path) or {"value": 1.0}
        return self.score_options(options, weights)

    def meta_review(self, daily_reports: list[dict]) -> dict:
        if len(daily_reports) < 3:
            return {"recommendation": "CONTINUE", "reason": "insufficient_data"}
        recent = daily_reports[-7:]
        win = sum(r.get("decision_wins", 0) /
                  max(r.get("decision_wins", 0) + r.get("decision_losses", 0), 1)
                  for r in recent) / len(recent)
        eff = sum(r.get("workflow_efficiency", 0) for r in recent) / len(recent)
        recs = []
        if win < 0.4: recs.append("Decision win rate low — review counters or pause decision cycle.")
        if eff < 0.8: recs.append("Workflow efficiency low — tighten schedule or pick cheaper variants.")
        if win > 0.7: recs.append("Strong win rate — consider higher-risk variants for faster climb.")
        return {"avg_win_rate": win, "workflow_efficiency": eff, "recommendations": recs}

    # ---- internals ----------------------------------------------------------

    def _cheapest(self, variants: dict) -> str:
        return min(variants, key=lambda v: variants[v].get("cost", 1e9))

    def _self_strongest(self, target_cfg) -> str:
        stats = self.memory.get_self_stats() or {}
        if not stats:
            stat_names = (target_cfg.get("activities", {})
                                   .get("decision", {})
                                   .get("stat_names", []))
            return stat_names[0] if stat_names else "default"
        return max(stats, key=stats.get)

    def _t(self, target_cfg, key):
        return (target_cfg.get("thresholds", {}).get(key, self.DEFAULTS[key]))


# Deprecated legacy aliases — kept so old call-sites keep compiling.
StrategyEngine = DecisionEngine
DecisionEngine.select_zone         = DecisionEngine.select_workflow_variant
DecisionEngine.select_combat_class = DecisionEngine.select_counter
DecisionEngine.should_pvp          = DecisionEngine.should_execute_decision
DecisionEngine.evaluate_gear       = DecisionEngine.evaluate_drop
```

## Wiring

- `WorkerAgent`     → `select_workflow_variant` + `evaluate_drop`.
- `StrategistAgent` → `should_execute_decision` + `select_counter`.
- `CuratorAgent`    → `select_trait` + `score_options` for milestone branches.
- `WatcherAgent`    → `meta_review` aggregated over the last 7 daily reports.

## Tests

Unit-tested under `tests/test_strategy.py`. Every canonical method has a
legacy-alias mirror so renaming never breaks old code. See `tests/test_audit.py`
for SelfAudit coverage of the engine's outputs.
