---
name: progress-monitor
version: 1.0.0
agent: capy
triggers: [timer_30min, session_start, after_operation, daily_report]
tools: [browser-automation, rpc-client, communicator]
autonomy: auto
---

# Progress Monitor Skill

## Purpose

Continuous read-only health & progress checks. Reads the operator's resource
state (native balance, secondary balances, on-target reserve), the target's
leaderboard / rank surface (if exposed), and the recent operation log.
Emits alerts via the configured `communicator` adapter and aggregates a daily
report.

This skill **never** initiates target actions. It is the read-side of the
agent.

## Capabilities

- `health_check()` — quick periodic check (default cadence: 30m).
- `rank_snapshot()` — record leaderboard / standings position if the target
  exposes one.
- `daily_report()` — end-of-day rollup.
- `detect_anomaly()` — flag drift (UI signature change, unexpected balance
  delta, rate-limit body, captcha).

## Reference Implementation

```python
from datetime import datetime, date, timezone

class ProgressMonitor:
    """Read-only watcher. Domain-neutral — vocabulary comes from target_cfg."""

    def __init__(self, browser, wallet, memory, communicator, target_cfg, thresholds):
        self.browser = browser
        self.wallet = wallet
        self.memory = memory
        self.communicator = communicator       # any notifier backend
        self.target_cfg = target_cfg
        self.thresholds = thresholds           # numeric guardrails from config

    # ----- core health check -----------------------------------------------

    async def health_check(self) -> dict:
        status: dict = {"timestamp": _utcnow()}

        # 1. Native gas balance (only if chain is enabled).
        if self.target_cfg.get("chain_family", "none") != "none":
            native = await self.wallet.get_native_balance()
            status["native_balance"] = float(native)
            if native < self.thresholds["gas_critical"]:
                await self._alert("critical", f"Gas critically low: {native:.6f}.")
                status["gas_critical"] = True

        # 2. On-target reserve / resource state.
        snap = await self.memory.get_latest_resource_state()
        if snap:
            reserve_pct = float(snap.get("native_balance_pct", 1.0))
            status["reserve_pct"] = reserve_pct
            crit = self.thresholds.get("reserve_pct_critical", 0.05)
            warn = self.thresholds.get("reserve_pct_warning",  0.10)
            if reserve_pct < crit:
                await self._alert(
                    "critical",
                    f"Reserve {reserve_pct*100:.1f}% — decision cycle disabled.",
                )
            elif reserve_pct < warn:
                await self._alert(
                    "warning",
                    f"Reserve {reserve_pct*100:.1f}% — limit high-stakes decisions.",
                )

        # 3. Failure streak.
        streak = await self.memory.get_consecutive_failures()
        status["consecutive_failures"] = streak
        limit = self.thresholds.get("consecutive_failure_limit", 3)
        if streak >= limit:
            await self._alert(
                "warning",
                f"{streak} consecutive failures — strategist paused.",
            )

        # 4. Persist snapshot.
        await self.memory.save_resource_state(status)
        return status

    # ----- rank snapshot ----------------------------------------------------

    async def rank_snapshot(self) -> dict:
        page = (self.target_cfg.get("pages", {}).get("rank")
                or self.target_cfg.get("pages", {}).get("leaderboard"))
        if not page or self.target_cfg.get("surface") == "mobile-app":
            return {"skipped": True, "reason": "no rank surface"}

        await self.browser.navigate(page)
        await self.browser.page.wait_for_timeout(2500)

        rows_sel = (self.target_cfg.get("selectors", {})
                                   .get("rank", {})
                                   .get("row")
                    or '.leaderboard-row,[data-rank],tr')
        rows = await self.browser.page.query_selector_all(rows_sel)
        leaderboard = []
        own_rank = None
        own_handle = self.target_cfg.get("identity", {}).get("handle", "")

        for row in rows[:20]:
            text = (await row.inner_text()).strip()
            parsed = self._parse_rank_row(text)
            if not parsed:
                continue
            leaderboard.append(parsed)
            if own_handle and parsed.get("name", "").lower() == own_handle.lower():
                own_rank = parsed["rank"]

        snapshot = {
            "timestamp": _utcnow(),
            "own_rank":  own_rank,
            "top": leaderboard[:10],
            "size": len(leaderboard),
        }

        prev = await self.memory.get_previous_rank_snapshot()
        if prev and prev.get("own_rank") and own_rank:
            delta = prev["own_rank"] - own_rank
            snapshot["direction"] = "up" if delta > 0 else ("down" if delta < 0 else "flat")
            if delta < 0 and abs(delta) >= self.thresholds.get("rank_drop_alert", 3):
                await self._alert(
                    "info",
                    f"Dropped {abs(delta)} positions — now at #{own_rank}.",
                )

        await self.memory.save_rank_snapshot(snapshot)
        return snapshot

    # ----- daily report -----------------------------------------------------

    async def daily_report(self) -> dict:
        today = date.today().isoformat()
        ops    = await self.memory.get_operations_today()
        tasks  = await self.memory.get_tasks_completed_today()
        snaps  = await self.memory.get_resource_state_history(days=1)

        def n(filter_fn): return sum(1 for o in ops if filter_fn(o))

        report = {
            "date": today,
            "workflow":   {"success": n(lambda o: o["operation_type"] == "workflow"  and o["outcome"] == "success"),
                            "failure": n(lambda o: o["operation_type"] == "workflow"  and o["outcome"] != "success")},
            "decision":   {"success": n(lambda o: o["operation_type"] == "decision"  and o["outcome"] == "success"),
                            "failure": n(lambda o: o["operation_type"] == "decision"  and o["outcome"] != "success")},
            "tasks":      {"completed": len(tasks)},
            "engagement": {"actions": n(lambda o: o["operation_type"] == "engagement")},
            "resource":   snaps[-1] if snaps else None,
        }

        wins   = report["decision"]["success"]
        losses = report["decision"]["failure"]
        win_rate = (wins / max(wins + losses, 1)) if (wins + losses) else None
        if win_rate is not None and win_rate < self.thresholds.get("decision_win_rate_warn", 0.4):
            report["recommendation"] = "Decision win rate low — review counters."

        await self.communicator.broadcast(channel="daily_report", payload=report)
        await self.memory.save_daily_report(report)
        return report

    # ----- helpers ----------------------------------------------------------

    def _parse_rank_row(self, text: str) -> dict | None:
        import re
        parts = text.split()
        if len(parts) < 3:
            return None
        try:
            return {
                "rank": int(parts[0]),
                "name": parts[1],
                "score": int(re.sub(r"\D", "", parts[-1]) or "0"),
            }
        except ValueError:
            return None

    async def _alert(self, severity: str, message: str) -> None:
        if self.communicator:
            await self.communicator.alert(severity=severity, message=message)
```

## Alert Conditions

| Condition                                | Severity | Action emitted via communicator |
|------------------------------------------|----------|-----------------------------------|
| `native_balance` < `gas_critical`        | critical | "Gas critically low" + faucet hint|
| `reserve_pct` < `reserve_pct_critical`   | critical | "Decision cycle disabled"         |
| `reserve_pct` < `reserve_pct_warning`    | warning  | "Limit high-stakes decisions"     |
| `consecutive_failures` ≥ limit           | warning  | "Strategist paused, review"       |
| `rank_drop_alert` positions in 24h       | info     | "Dropped N positions"             |
| UI signature change (selector miss rate) | warning  | "Pause, screenshot, alert"        |

All numeric thresholds come from `config/config.yaml` under
`thresholds.*`. They are **not** hard-coded in the skill.

## Daily Report Output (default channel)

```
📊 CAPY Daily Report — 2026-05-21

Workflow:   S5 / F1
Decision:   S2 / F0
Tasks:      5 completed
Engagement: 3 actions logged

Resource:   reserve 22.3%, native 0.42, secondary {usdc: 12.0}
Recommendation: Keep pushing — strong day.
```

The format and channel are entirely controlled by the `communicator` adapter
(see `tools/communicator/TOOL.md`); Telegram is one possible backend but not
required.
