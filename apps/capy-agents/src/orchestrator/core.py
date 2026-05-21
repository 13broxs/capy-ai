"""CapyOrchestrator — central coordinator for the CAPY multi-agent framework."""

from __future__ import annotations

from datetime import datetime
from typing import Any

from src.agents.base import BaseAgent
from src.llm.model_router import ModelRouter
from src.orchestrator.scheduler import CapyScheduler
from src.utils.logger import get_logger
from src.utils.time import utc_now
from src.utils.types import AgentName

log = get_logger("orchestrator")


class CapyOrchestrator:
    """Main orchestrator — scheduler, agent coordinator, operator gateway."""

    def __init__(self, router: ModelRouter, schedule_config: dict | None = None):
        self._router = router
        self._scheduler = CapyScheduler(schedule_config=schedule_config)
        self._agents: dict[AgentName, BaseAgent] = {}
        self._running = False
        self._cycle_count = 0
        self._last_cycle_time: datetime | None = None

        # Notifier set after agent registration.
        self._notifier = None

    # --- Agent Registration ---

    def register_agent(self, agent: BaseAgent) -> None:
        self._agents[agent.agent_name] = agent
        log.info("Registered agent: %s", agent.agent_name.value)

    def get_agent(self, name: AgentName) -> BaseAgent | None:
        return self._agents.get(name)

    # --- Lifecycle ---

    async def start(self) -> None:
        log.info("Starting CAPY Orchestrator...")

        watcher = self.get_agent(AgentName.WATCHER)
        if watcher and watcher.notifier:
            self._notifier = watcher.notifier

        # Register scheduled cycles based on which agents are registered.
        self._scheduler.register_health_cycle(self.run_health_cycle)
        if self.get_agent(AgentName.WORKER):
            self._scheduler.register_workflow_cycle(self.run_workflow_cycle)
        if self.get_agent(AgentName.CURATOR):
            self._scheduler.register_tasks_cycle(self.run_tasks_cycle)
        if self.get_agent(AgentName.STRATEGIST):
            self._scheduler.register_decision_cycle(self.run_decision_cycle)
        self._scheduler.register_daily_report(self.run_report_cycle)

        if self.get_agent(AgentName.COMMUNICATOR):
            self._scheduler.register_engagement_cycle(self.run_engagement_cycle)

        self._scheduler.start()
        self._running = True

        if self._notifier:
            await self._notifier.send(
                f"🟢 *CAPY Online*\n"
                f"Agents: {len(self._agents)}\n"
                f"Schedule: active"
            )

        log.info("Orchestrator started with %d agents", len(self._agents))

    async def shutdown(self) -> None:
        log.info("Shutting down...")
        self._scheduler.shutdown()

        # Close browser (all agents share one browser instance).
        for agent in self._agents.values():
            if hasattr(agent, "browser") and agent.browser:
                try:
                    await agent.browser.close()
                except Exception:
                    pass
                break

        if self._notifier:
            await self._notifier.send("🔴 *CAPY Offline*")

        await self._router.close()
        self._running = False
        log.info("Shutdown complete")

    # --- Cycle Runners ---

    async def run_health_cycle(self) -> None:
        watcher = self.get_agent(AgentName.WATCHER)
        if watcher:
            await watcher.run_cycle()
            self._cycle_count += 1
            self._last_cycle_time = utc_now()

    async def run_workflow_cycle(self) -> None:
        worker = self.get_agent(AgentName.WORKER)
        if worker:
            report = await worker.run_cycle()
            log.info("Workflow: %d actions, %s", report.actions_taken, report.notes)
            self._cycle_count += 1
            self._last_cycle_time = utc_now()

    async def run_tasks_cycle(self) -> None:
        curator = self.get_agent(AgentName.CURATOR)
        if curator:
            report = await curator.run_cycle()
            log.info("Tasks: %d actions, %s", report.actions_taken, report.notes)
            self._cycle_count += 1

    async def run_decision_cycle(self) -> None:
        strategist = self.get_agent(AgentName.STRATEGIST)
        if strategist:
            report = await strategist.run_cycle()
            log.info("Decision: %d actions, %s", report.actions_taken, report.notes)
            self._cycle_count += 1

    async def run_engagement_cycle(self) -> None:
        communicator = self.get_agent(AgentName.COMMUNICATOR)
        if communicator:
            report = await communicator.run_cycle()
            log.info("Engagement: %d actions, %s", report.actions_taken, report.notes)
            self._cycle_count += 1

    async def run_report_cycle(self) -> None:
        """Generate daily report from memory and send via notifier."""
        if not self._notifier:
            return

        watcher = self.get_agent(AgentName.WATCHER)
        if not watcher or not watcher.memory:
            return

        mem = watcher.memory
        today = await mem.get_operations_today()
        resource = await mem.get_latest_resource_state() or {}

        def _count(op_type: str, outcome: str) -> int:
            return sum(
                1 for r in today
                if (r.get("operation_type") == op_type or r.get("match_type") == op_type)
                and (r.get("outcome") == outcome or r.get("result") == outcome
                     or (outcome == "success" and r.get("result") == "win")
                     or (outcome == "failure" and r.get("result") == "loss"))
            )

        workflow_s = _count("workflow", "success")
        workflow_f = _count("workflow", "failure")
        decision_s = _count("decision", "success")
        decision_f = _count("decision", "failure")
        tasks = len(await mem.get_tasks_today())
        total_score = sum(
            float(r.get("score") or r.get("xp_gained", 0) or 0)
            for r in today
        )

        report_text = (
            f"📊 *CAPY Daily Report*\n"
            f"━━━━━━━━━━━━━━━━━━\n"
            f"Workflow: {workflow_s} ✓ / {workflow_f} ✗\n"
            f"Decision: {decision_s} ✓ / {decision_f} ✗\n"
            f"Tasks: {tasks} completed\n"
            f"Score: +{total_score}\n"
            f"Reserve: {resource.get('reserve_pct', 0) or 0:.1%}\n"
            f"Cycles: {self._cycle_count}\n"
        )

        await self._notifier.send(report_text)
        self._cycle_count += 1

    # --- Operator Commands (called by TelegramInterface) ---

    async def trigger_workflow(self) -> str:
        await self.run_workflow_cycle()
        return "✅ Workflow cycle completed"

    async def trigger_decision(self) -> str:
        await self.run_decision_cycle()
        return "✅ Decision cycle completed"

    async def trigger_tasks(self) -> str:
        await self.run_tasks_cycle()
        return "✅ Task sweep completed"

    async def trigger_engagement(self) -> str:
        await self.run_engagement_cycle()
        return "✅ Engagement cycle completed"

    async def trigger_report(self) -> str:
        await self.run_report_cycle()
        return "✅ Report sent"

    def pause(self) -> None:
        self._scheduler.pause()

    def resume(self) -> None:
        self._scheduler.resume()

    async def get_status(self) -> str:
        jobs = self._scheduler.get_jobs_summary()
        paused = "⏸ PAUSED" if self._scheduler.is_paused else "▶️ RUNNING"
        budget = self._router.get_budget_summary()
        budget_lines = "\n".join(f"  {k}: {v}" for k, v in budget.items())

        return (
            f"📊 *CAPY Status* {paused}\n"
            f"━━━━━━━━━━━━━━\n"
            f"Agents: {len(self._agents)}\n"
            f"Cycles: {self._cycle_count}\n"
            f"Last cycle: {self._last_cycle_time or 'never'}\n"
            f"Jobs: {len(jobs)} scheduled\n\n"
            f"*Budget:*\n{budget_lines}"
        )


# Backwards-compatible alias.
PhantomOrchestrator = CapyOrchestrator
