"""Strategy Engine — domain-neutral decision logic driven by the active target profile.

The engine itself is pure logic. It carries no opinions about combat,
gear, zones, or any other domain-specific concept. Every concrete
heuristic (variant ordering, counter-pick, decision gating, EV math)
reads its parameters from the target profile, so a single engine
instance serves any project type.

Public surface:
- `select_workflow_variant(state)`   — pick the highest-EV repeatable
  variant the agent can currently afford.
- `select_counter(counterparty)`     — counter-pick by configured map.
- `should_execute_decision(state)`   — gate high-stakes decisions on
  reserve / loss streak / daily cap.
- `evaluate_drop(item, equipped)`    — generic drop-handling decision
  (equip / hold / burn / sell) usable for any inventory game OR
  generic "asset comparison" workflow.
- `score_options(options, weights)`  — pick the best of N options by
  weighted keyword match, used for trait/milestone choices.
- `calculate_ev(p_win, exposure)`    — expected value of a risk-taking
  decision given win probability and exposure fraction.
"""

from __future__ import annotations

from typing import Any

from src.utils.config import load_config
from src.utils.targets import (
    get_active_target_config,
    get_resource_balance,
    get_target_decision_counters,
    get_target_workflow_variants,
    has_target_capability,
)


class StrategyEngine:
    """Pure logic. No I/O, no browser, no chain calls — just decisions."""

    def __init__(self, memory, config: dict | None = None, target: dict | None = None):
        self.memory = memory
        self.config = config or load_config()
        self.target = target or get_active_target_config(self.config)

    # --- Properties bound to the active target profile ---

    @property
    def counter_map(self) -> dict[str, str]:
        return get_target_decision_counters(self.target)

    @property
    def workflow_variants(self) -> dict[str, dict[str, Any]]:
        return get_target_workflow_variants(self.target)

    # Legacy aliases used by existing case studies / tests.
    @property
    def zones(self) -> dict[str, dict]:
        return self.workflow_variants

    # --- Workflow variant selection ---

    def select_workflow_variant(self, state: dict | None = None) -> str:
        """Pick the highest-EV workflow variant we can currently afford.

        Selection rules:
        1. Drop variants whose `cost * min_balance_multiple` exceeds the
           agent's current target-resource balance.
        2. If nothing is affordable, return the first `preferred_variants`
           entry (a stop-loss fallback). Otherwise pick the cheapest.
        3. Otherwise pick the variant with the highest configured
           `expected_reward` (alias: `xp_avg`), breaking ties by lowest
           cost.
        """
        if not has_target_capability(self.target, "workflow"):
            return ""

        variants = self.workflow_variants
        if not variants:
            return ""

        state = state or {}
        balance = get_resource_balance(
            state,
            self.target,
            default=state.get("resource_balance", 0) if state else 0,
        )

        workflow_cfg = self.target.get("activities", {}).get("workflow", {})
        min_multiple = workflow_cfg.get(
            "min_balance_multiple",
            workflow_cfg.get("safety_buffer", 3),
        )

        affordable = [
            (vid, data)
            for vid, data in variants.items()
            if float(data.get("cost", 0) or 0) * min_multiple <= balance
        ]

        if not affordable:
            preferred = (
                workflow_cfg.get("preferred_variants")
                or workflow_cfg.get("preferred_zones")
                or []
            )
            if preferred and preferred[0] in variants:
                return preferred[0]
            cheapest = min(variants.items(), key=lambda item: item[1].get("cost", 0))
            return cheapest[0]

        best = max(
            affordable,
            key=lambda item: (
                item[1].get("expected_reward", item[1].get("xp_avg", 0)),
                -item[1].get("cost", 0),
            ),
        )
        return best[0]

    # Legacy alias.
    def select_zone(self, wallet_state: dict | None) -> str:
        return self.select_workflow_variant(wallet_state)

    # --- Decision counter-pick ---

    def select_counter(self, counterparty: dict | None) -> str:
        """Look up the counter-pick for a counterparty's dominant stat.

        Returns "" when decisions are disabled. Falls back to the
        configured `default_class` when the dominant stat isn't in the
        counter map.
        """
        if not has_target_capability(self.target, "decision"):
            return ""

        decision_cfg = self.target.get("activities", {}).get("decision", {})
        default = decision_cfg.get("default_choice") or decision_cfg.get("default_class", "")
        if not counterparty:
            return default
        dominant = (counterparty.get("highest_stat") or counterparty.get("dominant_stat") or "")
        dominant = str(dominant).upper()
        if dominant in self.counter_map:
            return self.counter_map[dominant]
        return default

    # Legacy alias.
    def select_combat_class(self, opponent: dict | None) -> str:
        return self.select_counter(opponent)

    # --- Decision gating ---

    def should_execute_decision(self, state: dict) -> bool:
        """Decide whether to spend a high-stakes action right now.

        Gates:
        - hard reserve floor below which we never execute
        - max consecutive failures
        - daily cap of high-stakes actions
        - urgent task incentive (e.g. daily quest must complete)
        - reserve comfort level
        """
        if not has_target_capability(self.target, "decision"):
            return False

        reserve = state.get("agent_wallet_pct", state.get("reserve_pct", 0.0))
        failures = state.get("consecutive_failures",
                             state.get("consecutive_losses", 0))
        actions_today = state.get("decision_actions_today",
                                  state.get("pvp_matches_today", 0))
        urgent_task = state.get("urgent_task_incomplete",
                                state.get("daily_pvp_quest_incomplete", False))

        decision_cfg = self.target.get("activities", {}).get("decision", {})
        thresholds = self.config.get("thresholds", {})

        reserve_floor = decision_cfg.get(
            "reserve_floor",
            thresholds.get("reserve_critical", 0.08),
        )
        task_reserve_floor = decision_cfg.get(
            "task_reserve_floor",
            decision_cfg.get("quest_reserve_floor", 0.10),
        )
        comfortable_reserve = decision_cfg.get(
            "comfortable_reserve",
            thresholds.get("reserve_comfortable", 0.15),
        )
        daily_cap = decision_cfg.get(
            "daily_cap",
            decision_cfg.get("max_actions_per_day", 4),
        )
        max_failures = thresholds.get(
            "max_consecutive_failures",
            thresholds.get("max_consecutive_losses", 3),
        )

        # Hard stops
        if reserve < reserve_floor:
            return False
        if failures >= max_failures:
            return False
        if actions_today >= daily_cap:
            return False

        # Urgent task incentive
        if urgent_task and reserve >= task_reserve_floor:
            return True

        # Comfortable buffer → free to execute
        if reserve >= comfortable_reserve:
            return True

        # Marginal: only if there's an urgent task
        return bool(urgent_task)

    # Legacy alias.
    def should_pvp(self, state: dict) -> bool:
        return self.should_execute_decision(state)

    # --- Drop / asset evaluation ---

    def evaluate_drop(self, item: dict, currently_equipped: dict | None) -> str:
        """Decide what to do with a fresh drop / new asset.

        Returns one of `equip`, `hold`, `burn`, `sell`.
        Works for any domain where assets have a `rarity` (or `tier`,
        or `quality`) and an optional `slot` / `category`.
        """
        currently_equipped = currently_equipped or {}
        slot = item.get("slot") or item.get("category") or "default"
        current = currently_equipped.get(slot)
        item_rarity = float(
            item.get("rarity",
            item.get("tier",
            item.get("quality", 0))) or 0
        )
        if current is None:
            return "equip"

        current_rarity = float(current.get("rarity",
            current.get("tier", current.get("quality", 0))) or 0)

        if item_rarity > current_rarity:
            return "equip"
        elif item_rarity < current_rarity - 1:
            return "burn"
        else:
            return "hold"

    # Legacy alias (kept for case-study replay).
    def evaluate_gear(self, item: dict, current_equipped: dict | None) -> str:
        return self.evaluate_drop(item, current_equipped)

    # --- Generic weighted option scoring ---

    def score_options(
        self,
        options: list[dict],
        weights: dict[str, list[str]] | None = None,
        focus: str | None = None,
    ) -> int:
        """Pick the index of the best-scoring option by keyword weight.

        `options` is `[{"name": ..., "description": ...}, ...]`.
        `weights` maps a focus label to a keyword bag, e.g.:
            {"throughput": ["fast", "cheap"], "safety": ["defense", "shield"]}
        `focus` selects which weight bag to use. If both are None, an
        arbitrary scoring tie-break returns 0.
        """
        if not options:
            return -1
        weights = weights or {}
        bag = weights.get(focus or "", [])
        if not bag:
            return 0
        scores: list[int] = []
        for opt in options:
            text = " ".join(str(opt.get(k, "")) for k in ("description", "name")).lower()
            scores.append(sum(1 for kw in bag if kw in text))
        return scores.index(max(scores))

    # Legacy alias.
    def select_trait(self, options: list, build_focus: str = "pvp") -> int:
        weights = {
            "pvp": ["damage", "crit", "attack", "power", "pierce"],
            "pve": ["defense", "hp", "heal", "resist", "block"],
            "decision": ["damage", "crit", "attack", "power", "pierce"],
            "workflow": ["defense", "hp", "heal", "resist", "block"],
        }
        # legacy keys ("pvp"/"pve") remain valid through the same dict
        return self.score_options(options, weights=weights, focus=build_focus)

    # --- Expected value ---

    def calculate_ev(
        self,
        win_probability: float,
        exposure: float,
        win_reward: float = 0.10,
        loss_cost_factor: float = 0.10,
    ) -> float:
        """Expected value of a risk-taking decision.

        - `win_probability` ∈ [0, 1]
        - `exposure` is the fraction of total reserve at stake
        - `win_reward` is the average payoff on a win (absolute, not %)
        - `loss_cost_factor` is the share of `exposure` lost on a loss

        Positive EV → profitable; negative EV → skip.
        """
        return (
            win_probability * win_reward
            - (1.0 - win_probability) * (loss_cost_factor * exposure)
        )
