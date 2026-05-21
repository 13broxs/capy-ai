---
name: task-completion
version: 1.0.0
agent: capy
triggers: [task_check, daily_reset, task_available]
tools: [browser-automation, wallet-operations, engagement]
autonomy: auto
---

# Task Completion Skill

## Purpose

Sweep, prioritise, and complete every available **task** on the active target:
quests, daily check-ins, milestone progressions, referrals, account-linking,
content-engagement obligations, etc. The skill is domain-neutral — the actual
task vocabulary (`quest`, `mission`, `check-in`, `daily`, `bounty`, `airdrop
step`) is whatever the target uses.

Tasks are distinct from *workflow*: workflow is the **repeatable loop** the
target rewards directly; tasks are **discrete one-shot completions** whose
reward usually requires a manual claim.

## Capabilities

- `sweep()` — read every task line item from the active surface.
- `complete_one(task)` — route a single task to the right sub-skill.
- `claim_completed()` — click every claim/collect button currently exposed.
- `summarise()` — return a dict of `{available, completed, claimed, blocked}`.

## Task Priority Matrix

Priorities are **declared by the target profile** under
`activities.tasks.priorities`. The skill loads them at startup; it never
hardcodes a vertical-specific order. The CAPY default — applied when the
profile leaves the matrix blank — is:

```yaml
priorities:
  - { match: ".*health.*",         priority: 0, reason: "Health probes are free, never skip." }
  - { match: ".*daily.*workflow.*", priority: 1, reason: "Feeds workflow streak / multiplier." }
  - { match: ".*daily.*decision.*", priority: 2, reason: "Feeds decision streak. Skip if reserve low." }
  - { match: ".*check.?in.*",      priority: 3, reason: "Cheap, stacks daily." }
  - { match: ".*follow.*",         priority: 4, reason: "Social-verification one-shots." }
  - { match: ".*like.*",           priority: 5, reason: "Cheap engagement task." }
  - { match: ".*retweet.*|.*repost.*", priority: 6, reason: "Cheap engagement task." }
  - { match: ".*share.*",          priority: 7, reason: "Cheap engagement task." }
  - { match: ".*referral.*",       priority: 8, reason: "Opportunistic; depends on invite supply." }
  - { match: ".*milestone.*",      priority: 9, reason: "Passive — happens via workflow." }
```

## Reference Implementation

```python
class TaskSweeper:
    """Walks the configured tasks page, completes whatever it can, claims
    rewards. Domain-neutral — vocabulary comes from target_cfg."""

    def __init__(self, browser, workflow_runner, engagement, wallet, memory, target_cfg):
        self.browser = browser
        self.workflow = workflow_runner
        self.engagement = engagement
        self.wallet = wallet
        self.memory = memory
        self.target_cfg = target_cfg
        self._priorities = self._load_priorities()

    async def sweep(self) -> dict:
        await self._navigate_to_tasks_page()
        items = await self._parse_tasks()
        completed = []
        for item in sorted(items, key=lambda t: t["priority"]):
            if item["status"] != "incomplete":
                continue
            ok = await self._route_completion(item)
            if ok:
                completed.append(item["text"])

        claimed = await self._claim_completed()
        summary = {
            "available":  len(items),
            "completed":  len(completed),
            "claimed":    claimed,
            "blocked":    [t for t in items if t["status"] == "blocked"],
            "completed_titles": completed,
        }
        await self.memory.update_task_progress(items, summary)
        return summary

    # ----- routing ----------------------------------------------------------

    async def _route_completion(self, task: dict) -> bool:
        text = task["text"].lower()

        # 1. Workflow / decision streak tasks.
        if any(k in text for k in ("workflow", "run", "play", "session")):
            return await self._delegate(self.workflow.run_workflow())
        if any(k in text for k in ("decision", "fight", "duel", "vote")):
            return await self._delegate(self.workflow.run_decision())

        # 2. Engagement tasks — like/share/follow/retweet/share-link/etc.
        engagement_keywords = ("like", "share", "retweet", "repost",
                               "follow", "comment", "join", "connect",
                               "link", "verify")
        if any(k in text for k in engagement_keywords):
            return await self._delegate(
                self.engagement.run_action(self._extract_engagement_kind(text))
            )

        # 3. Wallet / on-chain interaction tasks (swap, bridge, sign-message).
        chain_keywords = ("swap", "bridge", "approve", "sign", "tx",
                          "transaction", "claim", "stake")
        if any(k in text for k in chain_keywords):
            return await self._delegate(self.wallet.run_chain_task(task))

        # 4. Mobile-only tasks (push, install, open-app).
        if self.target_cfg.get("surface") == "mobile-app":
            return await self._delegate(self._mobile_task(task))

        # 5. Unknown task: log and skip safely.
        await self.memory.log_skip(task, reason="no_route")
        return False

    # ----- helpers ----------------------------------------------------------

    async def _navigate_to_tasks_page(self) -> None:
        if self.target_cfg.get("surface") == "mobile-app":
            return                                                    # mobile harness owns this.
        page = (self.target_cfg.get("pages", {}).get("tasks")
                or self.target_cfg.get("pages", {}).get("quests")
                or self.target_cfg.get("pages", {}).get("home"))
        if page:
            await self.browser.navigate(page)
            await self.browser.page.wait_for_timeout(2500)

    async def _parse_tasks(self) -> list[dict]:
        sel_item   = self._selector("tasks", "item") or ".task-item,[data-task]"
        sel_status = self._selector("tasks", "status") or ".completed,.check,[data-done]"
        nodes      = await self.browser.page.query_selector_all(sel_item)
        items: list[dict] = []
        for node in nodes:
            text = (await node.inner_text() or "").strip()
            done = await node.query_selector(sel_status)
            status = "complete" if done else "incomplete"
            items.append({
                "text":     text,
                "status":   status,
                "priority": self._priority_for(text),
            })
        return items

    async def _claim_completed(self) -> int:
        sel = self._selector("tasks", "claim") or 'button:has-text("Claim"),[data-action="claim"]'
        buttons = await self.browser.page.query_selector_all(sel)
        claimed = 0
        for btn in buttons:
            if await btn.is_visible():
                try:
                    await btn.click()
                    await self.browser.page.wait_for_timeout(1500)
                    claimed += 1
                except Exception:
                    continue
        return claimed

    def _priority_for(self, text: str) -> int:
        text_l = text.lower()
        for rule in self._priorities:
            if re.search(rule["match"], text_l):
                return int(rule.get("priority", 99))
        return 99

    def _load_priorities(self) -> list[dict]:
        cfg = (self.target_cfg.get("activities", {})
                              .get("tasks", {})
                              .get("priorities"))
        return cfg or DEFAULT_TASK_PRIORITIES

    def _selector(self, area: str, key: str) -> str | None:
        return (self.target_cfg.get("selectors", {})
                              .get(area, {})
                              .get(key))

    def _extract_engagement_kind(self, text: str) -> str:
        for kind in ("like", "share", "retweet", "repost",
                     "follow", "comment", "join", "connect",
                     "link", "verify"):
            if kind in text:
                return kind
        return "generic"
```

## Daily Cadence

`CapyScheduler` triggers `tasks` cycles at the cadence declared by
`schedule.tasks_interval_hours` (default 6h). If the cycle finishes with
`summary["blocked"]` non-empty, the **CommunicatorAgent** raises an alert
through the configured notifier — *never* through Discord, Telegram, or any
hard-coded channel; the notifier backend is operator-supplied.
