"""StrategistAgent — high-stakes decision execution.

Replaces the old `FighterAgent` (PvP). The agent picks a high-stakes
action against a counterparty (or a configured high-cost target),
gates execution through `StrategyEngine.should_execute_decision`,
selects a counter-pick from the target's configured counter map,
then commits via the browser.

Domain-neutral. Counter-pick targets can be any opponent-like entity
(another agent, a competing bid, a chosen tier, etc.). The Strategist
never assumes combat semantics — it only assumes "there is a thing
with measurable stats, and we counter the highest one".
"""

from __future__ import annotations

import asyncio
import re
from typing import Any

from src.agents.base import BaseAgent
from src.utils.targets import (
    get_active_target_config,
    get_target_home_url,
    get_target_selector,
    get_target_stat_names,
    has_target_capability,
)
from src.utils.types import AgentName


class StrategistAgent(BaseAgent):
    """Executes a high-stakes decision: enter queue → inspect → counter-pick →
    commit → record outcome."""

    agent_name = AgentName.STRATEGIST

    async def _execute(self, **kwargs) -> dict[str, Any]:
        target = get_active_target_config()
        if not has_target_capability(target, "decision"):
            return {"notes": "Active target does not enable decision cycles."}

        home_url = get_target_home_url(target)
        if not home_url:
            return {"notes": "Active target has no home URL configured."}

        # Check whether strategy allows this cycle right now.
        state = await self.memory.get_latest_resource_state() or {}
        failures = await self.memory.get_consecutive_failures()
        actions_today = len(await self.memory.get_operations_today("decision"))

        decision_state = {
            "agent_wallet_pct": state.get("reserve_pct", 1.0),
            "reserve_pct": state.get("reserve_pct", 1.0),
            "consecutive_failures": failures,
            "consecutive_losses": failures,
            "decision_actions_today": actions_today,
            "pvp_matches_today": actions_today,
            "urgent_task_incomplete": not await self.memory.did_operation_today("decision"),
        }

        if not self.strategy.should_execute_decision(decision_state):
            self.log.info("Decision cycle skipped (strategy says no)")
            return {"notes": "Decision skipped by strategy gate."}

        # Navigate → entry → queue.
        await self.browser.navigate(home_url)
        await asyncio.sleep(2)

        entry_selector = get_target_selector(target, "decision", "entry")
        if entry_selector and not await self.browser.safe_click(entry_selector):
            return {"notes": "Decision entry selector did not respond."}
        await asyncio.sleep(2)

        queue_selector = get_target_selector(target, "decision", "queue")
        if queue_selector and not await self.browser.safe_click(queue_selector):
            return {"notes": "Queue / commit selector did not respond."}
        await asyncio.sleep(3)

        # Handle wallet entry fee if any.
        await self._handle_wallet_if_present()
        await asyncio.sleep(3)

        # Wait for counterparty info.
        counterparty_selector = get_target_selector(target, "decision", "opponent_stats")
        if counterparty_selector:
            found = await self.browser.wait_for_selector(counterparty_selector, timeout=60000)
            if not found:
                return {"notes": "No counterparty / opponent found."}

        counterparty = await self._read_counterparty(target)
        best_choice = self.strategy.select_counter(counterparty)
        self.log.info("Counter-pick: %s vs %s",
                      best_choice, counterparty.get("highest_stat"))

        # Select choice + confirm.
        if best_choice:
            for variant in [best_choice, best_choice.upper(), best_choice.lower()]:
                if await self.browser.safe_click(f'*:has-text("{variant}")', timeout=2000):
                    break

        confirm_selector = get_target_selector(target, "decision", "confirm")
        if confirm_selector:
            await self.browser.safe_click(confirm_selector)
        await asyncio.sleep(5)

        # Wait for result.
        result_selector = get_target_selector(target, "decision", "result_screen")
        if result_selector:
            await self.browser.wait_for_selector(result_selector, timeout=120000)
        await asyncio.sleep(2)
        await self.browser.screenshot("decision_result")

        # Parse outcome.
        full_text = (await self.browser.get_page_text() or "").lower()
        if any(w in full_text for w in ["victory", "won", "winner", "success"]):
            outcome = "success"
        elif any(w in full_text for w in ["defeat", "lost", "loser", "failure"]):
            outcome = "failure"
        else:
            outcome = "partial"

        cost = 0.0
        cost_text = await self.browser.extract_text(
            get_target_selector(target, "decision", "cost_text")
            or get_target_selector(target, "decision", "drain_text")
        )
        if cost_text:
            nums = re.findall(r"[\d.]+", cost_text)
            if nums:
                cost = float(nums[0])

        continue_selector = get_target_selector(target, "decision", "continue")
        if continue_selector:
            await self.browser.safe_click(continue_selector)

        # Record.
        await self.memory.record_operation(
            operation_type="decision",
            outcome=outcome,
            target_id=target.get("id"),
            context=counterparty.get("name"),
            score=0,
            cost=cost,
            payload={
                "choice": best_choice,
                "counterparty_stat": counterparty.get("highest_stat"),
                "counterparty_name": counterparty.get("name"),
            },
        )
        self._actions += 1

        return {"notes": f"Decision: {outcome}, choice={best_choice}, cost={cost}"}

    async def _read_counterparty(self, target: dict) -> dict:
        """Read counterparty info from the configured stat-panel selectors."""
        stat_names = get_target_stat_names(target)
        default_choice = self.strategy.select_counter(None)

        counterparty = {
            "name": "unknown",
            "highest_stat": default_choice,
            "stats": {},
        }
        name_selector = (
            get_target_selector(target, "decision", "opponent_name")
            or get_target_selector(target, "decision", "counterparty_name")
        )
        if name_selector:
            name = await self.browser.extract_text(name_selector)
            if name:
                counterparty["name"] = name.strip()

        stat_selector = (
            get_target_selector(target, "decision", "stat_value")
            or get_target_selector(target, "decision", "counterparty_stat_value")
        )
        if stat_selector and stat_names:
            els = await self.browser.page.query_selector_all(stat_selector)
            for i, el in enumerate(els[: len(stat_names)]):
                text = await el.text_content()
                if text and i < len(stat_names):
                    try:
                        counterparty["stats"][stat_names[i]] = int(text.strip())
                    except ValueError:
                        pass

            if counterparty["stats"]:
                counterparty["highest_stat"] = max(
                    counterparty["stats"], key=counterparty["stats"].get
                )

        await self.browser.screenshot("decision_counterparty")
        return counterparty

    async def _handle_wallet_if_present(self):
        if not self.wallet_manager or not self.browser:
            return
        for page in self.browser.context.pages:
            if "chrome-extension://" in page.url and "notification" in page.url:
                await self.wallet_manager.approve_transaction()
                break
