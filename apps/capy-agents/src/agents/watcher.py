"""WatcherAgent — health monitoring, resource checks, leaderboard tracking.

The Watcher is always-on. It tracks chain-aware resources (native gas +
target resource) when the target is chain-bound, plus error rates and
consecutive-failure streaks. It is the only agent that automatically
claims faucets if available.
"""

from __future__ import annotations

import os
from typing import Any

from src.agents.base import BaseAgent
from src.utils.config import load_config
from src.utils.targets import get_active_target_config
from src.utils.types import AgentName, HealthReport, HealthStatus, ResourceSnapshot


class WatcherAgent(BaseAgent):
    """Continuously monitors resource posture, error rates, and decision streaks."""

    agent_name = AgentName.WATCHER

    async def _execute(self, **kwargs) -> dict[str, Any]:
        cfg = load_config()
        target = get_active_target_config(cfg)
        thresholds = cfg.get("thresholds", {})
        chain_family = target.get("chain_family", "none")

        report = HealthReport()

        # RPC check (only meaningful for chain-bound targets).
        if chain_family != "none" and self.rpc:
            report.rpc_connected = await self.rpc.is_connected()
            if not report.rpc_connected:
                report.status = HealthStatus.CRITICAL
                report.alerts.append("RPC connection failed")
                await self._alert("🔴 RPC connection lost")
                self._actions += 1
                return {"notes": "RPC down"}

        # Wallet address — env wins, then YAML.
        wallet_addr = (
            os.environ.get("WALLET_ADDRESS", "")
            or cfg.get("wallet", {}).get("address", "")
            or ""
        )

        if wallet_addr and chain_family != "none" and self.rpc:
            native = await self.rpc.get_eth_balance(wallet_addr)
            report.resources.native_balance = native

            gas_critical = thresholds.get(
                "native_critical",
                thresholds.get("gas_critical_eth", 0.005),
            )
            if native < gas_critical:
                report.resources.native_sufficient = False
                report.status = HealthStatus.CRITICAL
                report.alerts.append(f"Native balance critical: {native:.4f}")
                await self._alert(f"⛽ Native balance critical: {native:.4f}")

                # Auto-claim faucet if available.
                if self.faucet:
                    claimed = await self.faucet.claim_best_available()
                    if claimed:
                        report.alerts.append(f"Faucet claimed: {claimed}")

        # Target-specific resource (token balance + reserve %).
        resource_cfg = target.get("resource", {})
        token_addr = resource_cfg.get("token_address")
        if token_addr and wallet_addr and self.rpc and chain_family == "evm":
            token_balance = await self.rpc.get_token_balance(token_addr, wallet_addr)
            reserve = await self.rpc.get_wallet_reserve_pct(token_addr, wallet_addr)
            report.resources.resource_balance = token_balance
            report.resources.reserve_pct = reserve

            critical = thresholds.get("reserve_critical", 0.08)
            hard_floor = thresholds.get("reserve_hard_floor", 0.03)
            if reserve < hard_floor:
                report.status = HealthStatus.CRITICAL
                report.resources.reserve_healthy = False
                report.alerts.append(
                    f"Reserve {reserve:.1%} — protocol may disable risky actions"
                )
                await self._alert(f"🚨 Reserve {reserve:.1%}")
            elif reserve < critical:
                report.status = HealthStatus.WARNING
                report.resources.reserve_healthy = False
                report.alerts.append(f"Reserve low: {reserve:.1%}")

        # Error rate
        recent_errors = await self.memory.get_recent_errors(hours=1)
        report.recent_errors = len(recent_errors)
        if report.recent_errors > 5:
            if report.status == HealthStatus.HEALTHY:
                report.status = HealthStatus.WARNING
            report.alerts.append(f"High error rate: {report.recent_errors}/hour")

        # Consecutive failures
        report.consecutive_failures = await self.memory.get_consecutive_failures()
        max_failures = thresholds.get(
            "max_consecutive_failures",
            thresholds.get("max_consecutive_losses", 3),
        )
        if report.consecutive_failures >= max_failures:
            report.alerts.append(f"Failure streak: {report.consecutive_failures}")
            await self._alert(
                f"📉 {report.consecutive_failures} consecutive failures"
            )

        # Persist snapshot.
        await self.memory.save_resource_state(
            target_id=target.get("id"),
            network=target.get("network"),
            wallet_address=wallet_addr or None,
            native_balance=report.resources.native_balance,
            resource_balance=report.resources.resource_balance,
            reserve_pct=report.resources.reserve_pct,
        )

        self._actions += 1
        return {"notes": f"Health: {report.status.value}, alerts={len(report.alerts)}"}

    async def _alert(self, msg: str):
        if self.notifier:
            await self.notifier.alert(msg)
