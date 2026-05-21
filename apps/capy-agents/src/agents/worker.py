"""WorkerAgent — repeatable workflow execution loop.

Replaces the old `GrinderAgent` (PvE). Domain-neutral. The agent walks
through the configured workflow:

    home → entry → variant → execute → result

`entry`, `variant`, `result_screen`, and `continue` selectors are read
from the active target's `selectors.workflow.*` block. The number of
in-flow steps (`scenario_steps`) and the bounded inner loop length
(`step_limit`) come from `activities.workflow.*`.

Any wallet popup that appears mid-flow is handed off to `WalletManager`,
which is itself backend-agnostic. The Worker never assumes MetaMask.
"""

from __future__ import annotations

import asyncio
import re
from typing import Any

from src.agents.base import BaseAgent
from src.utils.targets import (
    get_active_target_config,
    get_target_flow_value,
    get_target_home_url,
    get_target_selector,
    has_target_capability,
)
from src.utils.types import AgentName


class WorkerAgent(BaseAgent):
    """Repeatable workflow execution loop."""

    agent_name = AgentName.WORKER

    async def _execute(self, **kwargs) -> dict[str, Any]:
        target = get_active_target_config()
        if not has_target_capability(target, "workflow"):
            return {"notes": "Active target does not enable workflow execution."}

        home_url = get_target_home_url(target)
        if not home_url:
            return {"notes": "Active target has no home URL configured."}

        workflow_cfg = target.get("activities", {}).get("workflow", {})
        variant = kwargs.get("variant") or kwargs.get("zone")

        # Auto-select variant if not specified.
        if not variant:
            state = await self.memory.get_latest_resource_state() or {}
            variant = self.strategy.select_workflow_variant(state)
        if not variant:
            return {"notes": "No workflow variant configured for active target."}

        self.log.info("Workflow run → variant=%s", variant)

        # Navigate → entry.
        await self.browser.navigate(home_url)
        await asyncio.sleep(2)

        entry_selector = get_target_selector(target, "workflow", "entry")
        if entry_selector and not await self.browser.safe_click(entry_selector):
            await self.browser.screenshot("workflow_entry_missing")
            return {"notes": "Workflow entry selector did not respond."}

        await asyncio.sleep(2)

        # Variant selection (click by configured label).
        variant_details = workflow_cfg.get("variants", {}).get(variant) \
            or workflow_cfg.get("zones", {}).get(variant) or {}
        display = (
            variant_details.get("label")
            or variant_details.get("display_name")
            or variant
        )
        if not await self.browser.safe_click(f'*:has-text("{display}")'):
            return {"notes": f"Workflow variant '{variant}' not visible."}
        await asyncio.sleep(2)

        # Confirm-entry button (often triggers wallet popup).
        enter_selector = get_target_selector(target, "workflow", "enter")
        if enter_selector:
            await self.browser.safe_click(enter_selector)
            await asyncio.sleep(3)
            await self._handle_wallet_if_present()

        # Optional scripted scene transitions.
        scenario_steps = int(get_target_flow_value(target, "workflow", "scenario_steps", 0) or 0)
        continue_selector = get_target_selector(target, "workflow", "continue")
        for _ in range(max(scenario_steps, 0)):
            await asyncio.sleep(4)
            if continue_selector:
                await self.browser.safe_click(continue_selector, timeout=3000)

        # Optional bounded inner loop (e.g. boss rounds, repeated taps).
        inner_selector = get_target_selector(target, "workflow", "inner_action")
        result_selector = get_target_selector(target, "workflow", "result_screen")
        step_limit = int(get_target_flow_value(target, "workflow", "step_limit",
                                               get_target_flow_value(target, "workflow", "boss_round_limit", 0)) or 0)
        if inner_selector and result_selector and step_limit > 0:
            await self.browser.wait_for_selector(result_selector, timeout=15000)
            for _ in range(step_limit):
                if await self.browser.page.query_selector(result_selector):
                    break
                await self.browser.safe_click(inner_selector, timeout=3000)
                await asyncio.sleep(2)

        # Collect result.
        if result_selector:
            await self.browser.wait_for_selector(result_selector, timeout=10000)
        await asyncio.sleep(2)
        await self.browser.screenshot(f"workflow_result_{variant}")

        score = 0
        score_text = await self.browser.extract_text(
            get_target_selector(target, "workflow", "result_text")
        )
        if score_text:
            nums = re.findall(r"\d+", score_text)
            if nums:
                score = int(nums[0])

        full_text = (await self.browser.get_page_text() or "").lower()
        outcome = "failure" if any(
            w in full_text for w in ["defeat", "failed", "lost", "error"]
        ) else "success"

        if continue_selector:
            await self.browser.safe_click(continue_selector)

        # Record.
        await self.memory.record_operation(
            operation_type="workflow",
            outcome=outcome,
            target_id=target.get("id"),
            context=variant,
            score=score,
        )
        self._actions += 1

        return {"notes": f"Workflow {variant}: {outcome}, +{score} score"}

    async def check_resource_meter(self) -> int:
        """Read a generic resource meter (energy / credits / actions) from UI."""
        target = get_active_target_config()
        selector = get_target_selector(target, "workflow", "meter_display")
        if not selector:
            return 0
        text = await self.browser.extract_text(selector)
        if not text:
            return 0
        try:
            return int(text.split("/")[0].strip()) if "/" in text else int(text.strip())
        except ValueError:
            return 0

    # Legacy alias for case-study replay.
    async def check_energy(self) -> int:
        return await self.check_resource_meter()

    async def _handle_wallet_if_present(self):
        """Approve any pending wallet popup (any extension backend)."""
        if not self.wallet_manager or not self.browser:
            return
        for page in self.browser.context.pages:
            if "chrome-extension://" in page.url and "notification" in page.url:
                await self.wallet_manager.approve_transaction()
                break
