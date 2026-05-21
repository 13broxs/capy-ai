"""Integration tests for the CAPY multi-agent framework.

Asserts that canonical agent names + scheduler registration + scheduler
+ orchestrator import surface all work, and that the backwards-compat
aliases (`PhantomScheduler`, `GrinderAgent`, …) keep resolving.
"""

import asyncio
import unittest
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent.parent))

from src.utils.types import (
    AgentName, CycleReport, HealthReport, HealthStatus,
    ResourceSnapshot, WalletSnapshot,
    OperationType, OperationOutcome,
)
from src.utils.config import load_config, load_agents_config, load_schedule_config
from src.llm.model_router import ModelRouter, BudgetTracker
from src.orchestrator.scheduler import CapyScheduler, PhantomScheduler
from src.orchestrator.core import CapyOrchestrator, PhantomOrchestrator
from src.utils.time import utc_now


class TestTypes(unittest.TestCase):
    """Test pydantic data models + enums."""

    def test_canonical_agent_names(self):
        names = [a.value for a in AgentName]
        # Canonical names
        for name in ("orchestrator", "worker", "strategist", "curator",
                     "watcher", "communicator", "researcher"):
            self.assertIn(name, names)

    def test_operation_types(self):
        names = [o.value for o in OperationType]
        for name in ("workflow", "decision", "task", "engagement", "observation"):
            self.assertIn(name, names)

    def test_operation_outcomes(self):
        names = [o.value for o in OperationOutcome]
        for name in ("success", "failure", "partial", "skipped", "error"):
            self.assertIn(name, names)

    def test_cycle_report(self):
        report = CycleReport(
            agent=AgentName.WORKER,
            started_at=utc_now(),
            finished_at=utc_now(),
            actions_taken=3,
            notes="Workflow done",
        )
        self.assertEqual(report.agent, AgentName.WORKER)
        self.assertEqual(report.actions_taken, 3)

    def test_health_report(self):
        report = HealthReport(status=HealthStatus.WARNING)
        self.assertEqual(report.status, HealthStatus.WARNING)
        # Default ResourceSnapshot exposes both canonical + legacy alias.
        self.assertEqual(report.resources.native_balance, 0.0)
        self.assertEqual(report.resources.eth_balance, 0.0)

    def test_resource_snapshot(self):
        snap = ResourceSnapshot(native_balance=0.5, reserve_pct=0.12)
        self.assertTrue(snap.native_sufficient)
        self.assertTrue(snap.reserve_healthy)
        # Legacy aliases
        self.assertEqual(snap.eth_balance, 0.5)
        self.assertEqual(snap.gas_sufficient, True)

    def test_wallet_snapshot_is_resource_snapshot_alias(self):
        self.assertIs(WalletSnapshot, ResourceSnapshot)


class TestConfig(unittest.TestCase):
    """Test config loaders default to canonical names."""

    def test_load_agents_config_has_canonical_roles(self):
        cfg = load_agents_config()
        self.assertIn("models", cfg)
        self.assertIn("agents", cfg)
        for role in ("worker", "strategist", "curator", "watcher", "communicator"):
            self.assertIn(role, cfg["agents"])

    def test_load_schedule_config_has_canonical_cycles(self):
        cfg = load_schedule_config()
        self.assertIn("cycles", cfg)
        for cycle in ("workflow", "decision", "tasks", "engagement", "health"):
            self.assertIn(cycle, cfg["cycles"])

    def test_strategist_uses_stronger_model(self):
        cfg = load_agents_config()
        strategist = cfg["agents"]["strategist"]
        self.assertEqual(strategist["model"], "sonnet")
        self.assertIn("haiku", strategist["fallback"])


class TestBudgetTracker(unittest.TestCase):
    """Test LLM budget tracking."""

    def test_record_and_check(self):
        models = {"haiku": {"id": "test", "limits": {"per_month": 100}}}
        tracker = BudgetTracker(models)
        self.assertTrue(tracker.is_available("haiku"))
        for _ in range(5):
            tracker.record_call("haiku")
        usage = tracker.get_usage("haiku")
        self.assertEqual(usage["used"], 5)

    def test_budget_exhaustion(self):
        models = {"tiny": {"id": "test", "limits": {"per_month": 10}}}
        tracker = BudgetTracker(models)
        for _ in range(10):
            tracker.record_call("tiny")
        self.assertFalse(tracker.is_available("tiny"))


class TestScheduler(unittest.TestCase):
    """Test scheduler registration with canonical + legacy method names."""

    def test_scheduler_creation(self):
        scheduler = CapyScheduler()
        self.assertFalse(scheduler.is_paused)
        self.assertIsInstance(scheduler.get_jobs_summary(), list)

    def test_canonical_job_registration(self):
        scheduler = CapyScheduler()

        async def dummy():
            pass

        scheduler.register_health_cycle(dummy)
        scheduler.register_workflow_cycle(dummy)
        scheduler.register_decision_cycle(dummy)
        scheduler.register_tasks_cycle(dummy)
        scheduler.register_engagement_cycle(dummy)
        jobs = scheduler.get_jobs_summary()
        self.assertGreaterEqual(len(jobs), 5)

    def test_legacy_aliases_resolve(self):
        # The aliases must point to the same registration paths.
        scheduler = CapyScheduler()

        async def dummy():
            pass

        # Should not raise.
        scheduler.register_pve_cycle(dummy)
        scheduler.register_pvp_cycle(dummy)
        scheduler.register_quest_cycle(dummy)
        scheduler.register_social_cycle(dummy)
        self.assertIsInstance(scheduler, PhantomScheduler)


class TestOrchestratorAlias(unittest.TestCase):
    def test_phantom_orchestrator_is_capy_orchestrator(self):
        self.assertIs(PhantomOrchestrator, CapyOrchestrator)


class TestBaseAgent(unittest.TestCase):
    """Test BaseAgent abstract surface."""

    def test_cannot_instantiate(self):
        from src.agents.base import BaseAgent
        with self.assertRaises(TypeError):
            BaseAgent(router=None)

    def test_agent_has_name_worker(self):
        from src.agents.worker import WorkerAgent
        self.assertEqual(WorkerAgent.agent_name, AgentName.WORKER)

    def test_agent_has_name_strategist(self):
        from src.agents.strategist import StrategistAgent
        self.assertEqual(StrategistAgent.agent_name, AgentName.STRATEGIST)

    def test_legacy_agent_aliases_resolve(self):
        from src.agents import (
            GrinderAgent, FighterAgent, QuesterAgent, SocializerAgent,
            WorkerAgent, StrategistAgent, CuratorAgent, CommunicatorAgent,
        )
        self.assertIs(GrinderAgent, WorkerAgent)
        self.assertIs(FighterAgent, StrategistAgent)
        self.assertIs(QuesterAgent, CuratorAgent)
        self.assertIs(SocializerAgent, CommunicatorAgent)


if __name__ == "__main__":
    unittest.main()
