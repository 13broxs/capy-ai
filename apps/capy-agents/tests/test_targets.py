"""Unit tests for target profile helpers and scheduler aliases."""

import unittest
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent.parent))

from src.orchestrator.scheduler import CapyScheduler, PhantomScheduler
from src.utils.targets import (
    TargetConfigError,
    CAPABILITY_ALIASES,
    ensure_valid_target_config,
    get_effective_schedule_config,
    get_active_target_config,
    get_target_flow_value,
    get_target_selector,
    get_target_stat_names,
    get_target_workflow_variants,
    has_target_capability,
)


class TestTargets(unittest.TestCase):
    def test_legacy_games_are_mapped_to_target_profile(self):
        """Legacy `games.*` schema is normalised into the canonical target shape,
        including capability + activity rename (pve→workflow)."""
        cfg = {
            "agent": {"active_game": "legacy-target"},
            "games": {
                "legacy-target": {
                    "url": "https://legacy.example",
                    "network": "base-sepolia",
                    "token_address": "0x1234",
                    "pve": {"preferred_zones": ["safe-zone"]},
                }
            },
        }
        target = get_active_target_config(cfg)
        self.assertEqual(target["id"], "legacy-target")
        self.assertEqual(target["pages"]["home"], "https://legacy.example")
        self.assertEqual(target["resource"]["token_address"], "0x1234")
        # Canonical key: `workflow` (after pve→workflow rename).
        self.assertEqual(
            target["activities"]["workflow"]["preferred_zones"],
            ["safe-zone"],
        )

    def test_selector_lookup_uses_defaults_and_alias(self):
        """Selector lookup honours both canonical (`engagement`) and legacy
        (`social`) capability names."""
        cfg = {
            "agent": {"active_target": "t1"},
            "targets": {
                "defaults": {
                    "selectors": {
                        "social": {"like_button": "[data-testid='like']"}
                    }
                },
                "catalog": {"t1": {}},
            },
        }
        target = get_active_target_config(cfg)
        # Canonical lookup
        self.assertEqual(
            get_target_selector(target, "engagement", "like_button"),
            "[data-testid='like']",
        )
        # Legacy alias lookup
        self.assertEqual(
            get_target_selector(target, "social", "like_button"),
            "[data-testid='like']",
        )

    def test_capabilities_and_flow_values_merge_with_alias(self):
        """Capabilities + activities use canonical canonical names but legacy
        aliases (`pve`, `pvp`, `quests`, `social`) are translated."""
        cfg = {
            "agent": {"active_target": "t1"},
            "targets": {
                "defaults": {
                    "capabilities": {"pve": False, "quests": True},
                    "activities": {"pve": {"scenario_steps": 2}},
                },
                "catalog": {
                    "t1": {
                        "capabilities": {"pve": True},
                        "activities": {"pvp": {"stat_names": ["SPD", "POW"]}},
                    }
                },
            },
        }
        target = get_active_target_config(cfg)
        # Canonical capability lookup
        self.assertTrue(has_target_capability(target, "workflow"))
        self.assertTrue(has_target_capability(target, "tasks"))
        # Legacy alias still works
        self.assertTrue(has_target_capability(target, "pve"))
        self.assertTrue(has_target_capability(target, "quests"))
        self.assertEqual(
            get_target_flow_value(target, "workflow", "scenario_steps"), 2
        )
        self.assertEqual(
            get_target_flow_value(target, "pve", "scenario_steps"), 2
        )
        self.assertEqual(get_target_stat_names(target), ["SPD", "POW"])

    def test_workflow_variants_accept_legacy_zones_key(self):
        target = get_active_target_config({
            "agent": {"active_target": "t1"},
            "targets": {
                "defaults": {},
                "catalog": {
                    "t1": {
                        "activities": {
                            "workflow": {
                                "zones": {"foo": {"cost": 10}},
                            }
                        }
                    }
                },
            },
        })
        variants = get_target_workflow_variants(target)
        self.assertIn("foo", variants)


class TestScheduler(unittest.TestCase):
    def test_engagement_interval_canonical_key(self):
        scheduler = CapyScheduler()
        scheduler._config = {"cycles": {"engagement": {"interval_hours": 3}}}

        async def dummy():
            return None

        scheduler.register_engagement_cycle(dummy)
        job = scheduler._scheduler.get_job("engagement_cycle")
        self.assertIsNotNone(job)
        self.assertEqual(job.trigger.interval.total_seconds(), 3 * 3600)

    def test_engagement_interval_legacy_social_key(self):
        scheduler = CapyScheduler()
        scheduler._config = {"cycles": {"social": {"interval_hours": 5}}}

        async def dummy():
            return None

        # Use the canonical method, fed by legacy key — still works.
        scheduler.register_engagement_cycle(dummy)
        job = scheduler._scheduler.get_job("engagement_cycle")
        self.assertIsNotNone(job)
        self.assertEqual(job.trigger.interval.total_seconds(), 5 * 3600)

    def test_scheduler_accepts_override_config(self):
        scheduler = CapyScheduler({"cycles": {"health": {"interval_minutes": 5}}})

        async def dummy():
            return None

        scheduler.register_health_cycle(dummy)
        job = scheduler._scheduler.get_job("health_check")
        self.assertEqual(job.trigger.interval.total_seconds(), 5 * 60)

    def test_phantom_scheduler_is_capy_scheduler(self):
        self.assertIs(PhantomScheduler, CapyScheduler)


class TestTargetValidation(unittest.TestCase):
    def test_effective_schedule_merges_target_overrides(self):
        merged = get_effective_schedule_config(
            {"cycles": {"health": {"interval_minutes": 30}}},
            {"schedule": {"cycles": {"health": {"interval_minutes": 10}}}},
        )
        self.assertEqual(merged["cycles"]["health"]["interval_minutes"], 10)

    def test_validation_rejects_disabled_template_target(self):
        target = {
            "id": "generic-evm-template",
            "enabled": False,
            "chain_family": "evm",
            "capabilities": {"health": True},
            "network": "base-sepolia",
        }
        with self.assertRaises(TargetConfigError):
            ensure_valid_target_config(target, {"networks": {"base-sepolia": {}}})

    def test_validation_rejects_invalid_decision_target(self):
        # Decision-enabled target missing stat_names.
        target = {
            "id": "bad-decision",
            "enabled": True,
            "chain_family": "evm",
            "network": "base-sepolia",
            "pages": {"home": "https://example.testnet"},
            "capabilities": {"decision": True},
            "selectors": {
                "decision": {
                    "entry": "button", "queue": "button",
                    "result_screen": ".result",
                }
            },
            "activities": {"decision": {"stat_names": []}},
        }
        with self.assertRaises(TargetConfigError):
            ensure_valid_target_config(target, {"networks": {"base-sepolia": {}}})

    def test_validation_accepts_pure_web_target(self):
        """chain_family=none + tasks capability should validate without RPC."""
        target = {
            "id": "pure-web",
            "enabled": True,
            "chain_family": "none",
            "surface": "web-app",
            "capabilities": {"health": True, "tasks": True},
            "pages": {"home": "https://web.example", "tasks": "https://web.example/tasks"},
            "selectors": {"tasks": {
                "item": ".task-item",
                "claim": "button:has-text('Claim')",
            }},
        }
        # No raise.
        ensure_valid_target_config(target, {"networks": {}})

    def test_validation_skips_browser_checks_for_mobile_surface(self):
        target = {
            "id": "mobile-only",
            "enabled": True,
            "chain_family": "none",
            "surface": "mobile-app",
            "capabilities": {"health": True, "tasks": True},
            "pages": {},                 # no home url — OK for mobile.
            "selectors": {},             # no selectors — OK for mobile.
        }
        ensure_valid_target_config(target, {"networks": {}})


class TestCapabilityAliases(unittest.TestCase):
    def test_alias_map(self):
        self.assertEqual(CAPABILITY_ALIASES["pve"], "workflow")
        self.assertEqual(CAPABILITY_ALIASES["pvp"], "decision")
        self.assertEqual(CAPABILITY_ALIASES["quests"], "tasks")
        self.assertEqual(CAPABILITY_ALIASES["social"], "engagement")


if __name__ == "__main__":
    unittest.main()
