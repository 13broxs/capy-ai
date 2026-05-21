"""CuratorAgent — task / quest / claim list completion.

Replaces the old `QuesterAgent`. Walks the active target's task page,
parses every visible item, prioritises items that are claimable, then
claims them. Keeps the high-level shape of "list → filter → claim →
record" while being domain-neutral about what a "task" is — daily
mission, points campaign check-in, governance claim, marketplace
listing renewal, etc.
"""

from __future__ import annotations

import asyncio
from typing import Any

from src.agents.base import BaseAgent
from src.utils.targets import (
    get_active_target_config,
    get_target_home_url,
    get_target_page,
    get_target_selector,
    has_target_capability,
)
from src.utils.types import AgentName


class CuratorAgent(BaseAgent):
    """Iterates through the active target's task list and claims what is
    claimable, recording outcomes for downstream routing."""

    agent_name = AgentName.CURATOR

    async def _execute(self, **kwargs) -> dict[str, Any]:
        target = get_active_target_config()
        if not has_target_capability(target, "tasks"):
            return {"notes": "Active target does not enable tasks."}

        tasks_url = (
            get_target_page(target, "tasks")
            or get_target_page(target, "quests")
            or get_target_home_url(target)
        )
        if not tasks_url:
            return {"notes": "Active target has no tasks URL configured."}

        await self.browser.navigate(tasks_url)
        await asyncio.sleep(2)

        entry_selector = get_target_selector(target, "tasks", "entry")
        if entry_selector and not await self.browser.safe_click(entry_selector):
            return {"notes": "Tasks entry selector did not respond."}
        await asyncio.sleep(2)

        await self.browser.screenshot("tasks_overview")

        tasks = await self._read_tasks(target)
        self.log.info("Found %d tasks", len(tasks))

        claimed: list[str] = []
        for t in self._prioritize(tasks):
            if t["status"] == "claimable":
                if await self._claim(target, t):
                    claimed.append(t["title"])
                    await self.memory.record_task(
                        t.get("type", "daily"),
                        t["title"],
                        "claimed",
                        target_id=target.get("id"),
                    )
                    self._actions += 1

        return {"notes": f"Claimed {len(claimed)} tasks: {claimed}"}

    async def _read_tasks(self, target: dict) -> list[dict]:
        """Parse the visible task list."""
        tasks: list[dict] = []
        item_selector = get_target_selector(target, "tasks", "item")
        if not item_selector:
            return tasks

        items = await self.browser.page.query_selector_all(item_selector)
        for item in items:
            task = {"title": "", "status": "unknown",
                    "type": "unknown", "element": item}

            title_selector = get_target_selector(target, "tasks", "title")
            if title_selector:
                title_el = await item.query_selector(title_selector)
                if title_el:
                    task["title"] = (await title_el.text_content() or "").strip()

            text = (await item.text_content() or "").lower()
            if "claim" in text or "ready" in text:
                task["status"] = "claimable"
            elif "completed" in text or "done" in text:
                task["status"] = "completed"
            else:
                task["status"] = "incomplete"

            title_lower = task["title"].lower()
            if any(w in title_lower for w in ["workflow", "grind", "training", "run", "loop"]):
                task["type"] = "workflow"
            elif any(w in title_lower for w in ["decision", "match", "vote", "bid", "duel", "battle"]):
                task["type"] = "decision"
            elif any(w in title_lower for w in ["like", "share", "retweet", "post", "twitter", "x.com", "discord", "telegram"]):
                task["type"] = "engagement"
            else:
                task["type"] = "misc"

            tasks.append(task)
        return tasks

    def _prioritize(self, tasks: list[dict]) -> list[dict]:
        priority = {"claimable": 0, "incomplete": 1, "completed": 2, "unknown": 3}
        return sorted(tasks, key=lambda t: priority.get(t["status"], 9))

    async def _claim(self, target: dict, task: dict) -> bool:
        claim_selector = get_target_selector(target, "tasks", "claim")
        if not claim_selector:
            return False
        try:
            el = task.get("element")
            if el:
                btn = await el.query_selector(claim_selector)
                if btn:
                    await btn.click()
                    await asyncio.sleep(2)
                    return True
        except Exception:
            pass
        return False
