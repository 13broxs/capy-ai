"""APScheduler-based cycle manager for the CAPY framework."""

from __future__ import annotations

from typing import Callable, Coroutine

from apscheduler.schedulers.asyncio import AsyncIOScheduler
from apscheduler.triggers.cron import CronTrigger
from apscheduler.triggers.interval import IntervalTrigger

from src.utils.config import load_schedule_config
from src.utils.logger import get_logger

log = get_logger("orchestrator.scheduler")


def _cycle_cfg(cfg: dict, *names: str) -> dict:
    """Return the first matching cycle dict, walking legacy aliases too."""
    cycles = cfg.get("cycles", {})
    for name in names:
        section = cycles.get(name)
        if isinstance(section, dict):
            return section
    return {}


class CapyScheduler:
    """Manage all scheduled agent cycles."""

    def __init__(self, schedule_config: dict | None = None):
        self._scheduler = AsyncIOScheduler(
            job_defaults={"coalesce": True, "max_instances": 1},
        )
        self._config = schedule_config or load_schedule_config()
        self._paused = False

    def register_health_cycle(self, func: Callable[..., Coroutine]) -> None:
        minutes = _cycle_cfg(self._config, "health").get("interval_minutes", 30)
        self._scheduler.add_job(
            func, IntervalTrigger(minutes=minutes),
            id="health_check", name="Health Check",
            replace_existing=True,
        )
        log.info("Registered health check every %dm", minutes)

    def register_workflow_cycle(self, func: Callable[..., Coroutine]) -> None:
        hours = _cycle_cfg(self._config, "workflow", "pve").get("interval_hours", 4)
        self._scheduler.add_job(
            func, IntervalTrigger(hours=hours),
            id="workflow_cycle", name="Workflow Cycle",
            replace_existing=True,
        )
        log.info("Registered workflow cycle every %dh", hours)

    # Legacy alias.
    def register_pve_cycle(self, func):
        self.register_workflow_cycle(func)

    def register_tasks_cycle(self, func: Callable[..., Coroutine]) -> None:
        hours = _cycle_cfg(self._config, "tasks", "quest").get("interval_hours", 6)
        self._scheduler.add_job(
            func, IntervalTrigger(hours=hours),
            id="tasks_cycle", name="Task Sweep",
            replace_existing=True,
        )
        log.info("Registered task cycle every %dh", hours)

    # Legacy alias.
    def register_quest_cycle(self, func):
        self.register_tasks_cycle(func)

    def register_decision_cycle(self, func: Callable[..., Coroutine]) -> None:
        times = _cycle_cfg(self._config, "decision", "pvp").get(
            "times_utc", ["08:00", "20:00"]
        )
        for i, t in enumerate(times):
            h, m = t.split(":")
            self._scheduler.add_job(
                func, CronTrigger(hour=int(h), minute=int(m)),
                id=f"decision_{i}", name=f"Decision Window {t}",
                replace_existing=True,
            )
        log.info("Registered decision cycles at %s UTC", times)

    # Legacy alias.
    def register_pvp_cycle(self, func):
        self.register_decision_cycle(func)

    def register_daily_report(self, func: Callable[..., Coroutine]) -> None:
        cron = _cycle_cfg(self._config, "report").get("daily_digest", "0 0 * * *")
        parts = cron.split()
        self._scheduler.add_job(
            func, CronTrigger(
                minute=parts[0], hour=parts[1], day=parts[2],
                month=parts[3], day_of_week=parts[4],
            ),
            id="daily_report", name="Daily Report",
            replace_existing=True,
        )
        log.info("Registered daily report: %s", cron)

    def register_engagement_cycle(self, func: Callable[..., Coroutine]) -> None:
        hours = _cycle_cfg(self._config, "engagement", "social").get(
            "interval_hours", 8
        )
        self._scheduler.add_job(
            func, IntervalTrigger(hours=hours),
            id="engagement_cycle", name="Engagement Cycle",
            replace_existing=True,
        )
        log.info("Registered engagement cycle every %sh", hours)

    # Legacy alias.
    def register_social_cycle(self, func):
        self.register_engagement_cycle(func)

    # --- Lifecycle ---

    def start(self) -> None:
        if not self._scheduler.running:
            self._scheduler.start()
            log.info(
                "Scheduler started with %d jobs",
                len(self._scheduler.get_jobs()),
            )

    def pause(self) -> None:
        self._scheduler.pause()
        self._paused = True
        log.info("Scheduler paused")

    def resume(self) -> None:
        self._scheduler.resume()
        self._paused = False
        log.info("Scheduler resumed")

    def shutdown(self) -> None:
        if self._scheduler.running:
            self._scheduler.shutdown(wait=False)
            log.info("Scheduler shutdown")

    def get_jobs_summary(self) -> list[dict[str, str]]:
        results: list[dict[str, str]] = []
        for job in self._scheduler.get_jobs():
            next_run = "paused"
            try:
                if job.next_run_time:
                    next_run = str(job.next_run_time)
            except AttributeError:
                pass
            results.append({"id": job.id, "name": job.name, "next_run": next_run})
        return results

    @property
    def is_paused(self) -> bool:
        return self._paused


# Backwards-compatible alias.
PhantomScheduler = CapyScheduler
