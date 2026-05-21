"""Unit tests for StrategyEngine — pure logic, no I/O.

The strategy engine is domain-neutral. These tests bind it to an
arbitrary, fully synthetic target config so we exercise the decision
machinery without leaning on any specific project's vocabulary. The
historical PvE/PvP test cases are still here, exercised through the
legacy aliases (`select_zone`, `should_pvp`, `evaluate_gear`,
`select_combat_class`) so we also assert backward-compat.
"""

import unittest
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent.parent))

from src.strategy.engine import StrategyEngine


class MockMemory:
    pass


# A synthetic, domain-neutral target profile. Capabilities use both
# the canonical and legacy names to assert alias mapping works.
TARGET_CONFIG = {
    "capabilities": {"workflow": True, "decision": True},
    "activities": {
        "workflow": {
            "min_balance_multiple": 3,
            "preferred_variants": ["cheap-loop"],
            "variants": {
                "cheap-loop":     {"cost": 70,   "expected_reward": 30},
                "small-loop":     {"cost": 130,  "expected_reward": 45},
                "medium-loop":    {"cost": 270,  "expected_reward": 65},
                "fast-loop":      {"cost": 400,  "expected_reward": 90},
                "premium-loop":   {"cost": 670,  "expected_reward": 120},
                "boss-loop":      {"cost": 1000, "expected_reward": 160},
            },
        },
        "decision": {
            "counter_map": {
                "RUSH": "BLOCK",
                "BLOCK": "FLANK",
                "FLANK": "HOLD",
                "HOLD": "RUSH",
            },
            "default_choice": "HOLD",
            "reserve_floor": 0.08,
            "task_reserve_floor": 0.10,
            "comfortable_reserve": 0.15,
            "daily_cap": 4,
            "stat_names": ["RUSH", "BLOCK", "FLANK", "HOLD"],
        },
    },
    "resource": {
        "balance_keys": ["resource_balance", "native_balance"],
    },
}


class TestCounterPick(unittest.TestCase):
    def setUp(self):
        self.engine = StrategyEngine(MockMemory(), config={}, target=TARGET_CONFIG)

    def test_counter_rush(self):
        self.assertEqual(
            self.engine.select_counter({"highest_stat": "RUSH"}), "BLOCK"
        )

    def test_counter_block(self):
        self.assertEqual(
            self.engine.select_counter({"highest_stat": "BLOCK"}), "FLANK"
        )

    def test_unknown_stat_defaults(self):
        self.assertEqual(
            self.engine.select_counter({"highest_stat": "UNKNOWN"}), "HOLD"
        )

    def test_empty_counterparty(self):
        self.assertEqual(self.engine.select_counter({}), "HOLD")

    def test_legacy_alias_select_combat_class(self):
        self.assertEqual(
            self.engine.select_combat_class({"highest_stat": "FLANK"}), "HOLD"
        )


class TestWorkflowVariantSelection(unittest.TestCase):
    def setUp(self):
        self.engine = StrategyEngine(MockMemory(), config={}, target=TARGET_CONFIG)

    def test_rich_resource_picks_best(self):
        variant = self.engine.select_workflow_variant({"resource_balance": 50000})
        self.assertEqual(variant, "boss-loop")

    def test_poor_resource_picks_cheap(self):
        variant = self.engine.select_workflow_variant({"resource_balance": 250})
        self.assertEqual(variant, "cheap-loop")

    def test_zero_balance_fallback(self):
        variant = self.engine.select_workflow_variant({"resource_balance": 0})
        # No affordable variant → preferred_variants takes over.
        self.assertEqual(variant, "cheap-loop")

    def test_moderate_resource(self):
        # 270 * 3 = 810 ≤ 1000 → medium-loop affordable, 400 * 3 = 1200 > 1000.
        variant = self.engine.select_workflow_variant({"resource_balance": 1000})
        self.assertEqual(variant, "medium-loop")

    def test_legacy_alias_select_zone(self):
        self.assertEqual(
            self.engine.select_zone({"resource_balance": 50000}), "boss-loop"
        )


class TestShouldExecuteDecision(unittest.TestCase):
    def setUp(self):
        self.engine = StrategyEngine(MockMemory(), config={}, target=TARGET_CONFIG)

    def test_low_reserve_blocks(self):
        result = self.engine.should_execute_decision({
            "reserve_pct": 0.07,
            "consecutive_failures": 0,
            "decision_actions_today": 0,
            "urgent_task_incomplete": True,
        })
        self.assertFalse(result)

    def test_failure_streak_blocks(self):
        result = self.engine.should_execute_decision({
            "reserve_pct": 0.20,
            "consecutive_failures": 3,
            "decision_actions_today": 0,
            "urgent_task_incomplete": True,
        })
        self.assertFalse(result)

    def test_daily_cap_blocks(self):
        result = self.engine.should_execute_decision({
            "reserve_pct": 0.20,
            "consecutive_failures": 0,
            "decision_actions_today": 4,
            "urgent_task_incomplete": False,
        })
        self.assertFalse(result)

    def test_comfortable_allows(self):
        result = self.engine.should_execute_decision({
            "reserve_pct": 0.20,
            "consecutive_failures": 0,
            "decision_actions_today": 1,
            "urgent_task_incomplete": False,
        })
        self.assertTrue(result)

    def test_disabled_capability_blocks(self):
        engine = StrategyEngine(
            MockMemory(),
            config={},
            target={
                "capabilities": {"decision": False},
                "activities": {"decision": {"default_choice": "HOLD"}},
            },
        )
        self.assertFalse(engine.should_execute_decision({"reserve_pct": 1.0}))

    def test_urgent_task_with_marginal_reserve(self):
        result = self.engine.should_execute_decision({
            "reserve_pct": 0.12,
            "consecutive_failures": 1,
            "decision_actions_today": 0,
            "urgent_task_incomplete": True,
        })
        self.assertTrue(result)

    def test_legacy_alias_should_pvp(self):
        self.assertTrue(self.engine.should_pvp({
            "agent_wallet_pct": 0.20,
            "consecutive_losses": 0,
            "pvp_matches_today": 1,
            "daily_pvp_quest_incomplete": False,
        }))


class TestDropEvaluation(unittest.TestCase):
    def setUp(self):
        self.engine = StrategyEngine(MockMemory(), config={}, target=TARGET_CONFIG)

    def test_equip_empty_slot(self):
        self.assertEqual(
            self.engine.evaluate_drop({"rarity": 1, "slot": "primary"}, {}),
            "equip",
        )

    def test_equip_upgrade(self):
        self.assertEqual(
            self.engine.evaluate_drop(
                {"rarity": 3, "slot": "primary"},
                {"primary": {"rarity": 1}},
            ),
            "equip",
        )

    def test_burn_much_worse(self):
        self.assertEqual(
            self.engine.evaluate_drop(
                {"rarity": 0, "slot": "primary"},
                {"primary": {"rarity": 3}},
            ),
            "burn",
        )

    def test_hold_similar(self):
        self.assertEqual(
            self.engine.evaluate_drop(
                {"rarity": 2, "slot": "primary"},
                {"primary": {"rarity": 3}},
            ),
            "hold",
        )

    def test_works_with_tier_or_quality_aliases(self):
        # Mixing key names: `tier` and `quality` map to the same axis.
        self.assertEqual(
            self.engine.evaluate_drop(
                {"tier": 4, "category": "primary"},
                {"primary": {"quality": 2}},
            ),
            "equip",
        )

    def test_legacy_alias_evaluate_gear(self):
        self.assertEqual(
            self.engine.evaluate_gear(
                {"rarity": 0, "slot": "weapon"},
                {"weapon": {"rarity": 3}},
            ),
            "burn",
        )


class TestEV(unittest.TestCase):
    def setUp(self):
        self.engine = StrategyEngine(MockMemory(), config={}, target=TARGET_CONFIG)

    def test_positive_ev(self):
        ev = self.engine.calculate_ev(0.8, 0.20)
        self.assertGreater(ev, 0)

    def test_negative_ev(self):
        # Low p_win + high exposure → negative EV with default factors.
        ev = self.engine.calculate_ev(0.05, 1.0,
                                       win_reward=0.10, loss_cost_factor=0.5)
        self.assertLess(ev, 0)

    def test_explicit_factors(self):
        ev = self.engine.calculate_ev(0.5, 1.0,
                                       win_reward=0.20, loss_cost_factor=0.10)
        # 0.5*0.20 - 0.5*(0.10*1.0) = 0.10 - 0.05 = 0.05
        self.assertAlmostEqual(ev, 0.05)


class TestCapabilities(unittest.TestCase):
    def test_disabled_workflow_capability_returns_empty(self):
        engine = StrategyEngine(
            MockMemory(),
            config={},
            target={
                "capabilities": {"workflow": False},
                "activities": {"workflow": {"variants": {}}},
            },
        )
        self.assertEqual(
            engine.select_workflow_variant({"resource_balance": 999}), ""
        )


if __name__ == "__main__":
    unittest.main()
