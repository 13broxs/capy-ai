"""Unit tests for SelfAudit (x1-style audit) on the generalised schema.

The fake memory exposes both the new canonical surface (`get_recent_operations`,
`get_latest_resource_state`, `get_consecutive_failures`) and the legacy
aliases so we also assert backward-compat.
"""

import asyncio
import sys
import unittest
from datetime import timedelta
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent.parent))

from src.strategy.audit import SelfAudit
from src.utils.time import utc_now


class _FakeMemory:
    def __init__(
        self,
        operations=None,
        errors=None,
        resource=None,
        failures=0,
    ):
        self._operations = operations or []
        self._errors = errors or []
        self._resource = resource
        self._failures = failures

    # Canonical surface
    async def get_recent_operations(self, limit=50):
        return self._operations

    async def get_recent_errors(self, hours=24):
        return self._errors

    async def get_latest_resource_state(self):
        return self._resource

    async def get_consecutive_failures(self, operation_type="decision"):
        return self._failures

    # Legacy alias surface — kept for backward-compat
    async def get_recent_matches(self, limit=50):
        return self._operations

    async def get_latest_wallet_state(self):
        return self._resource

    async def get_consecutive_losses(self):
        return self._failures


def _ts(hours_ago: float) -> str:
    return (utc_now() - timedelta(hours=hours_ago)).isoformat()


class TestSelfAudit(unittest.TestCase):
    def test_no_activity_is_critical(self):
        audit = SelfAudit(_FakeMemory())
        report = asyncio.run(audit.run(hours=24))
        titles = [f.title for f in report.findings]
        self.assertIn("No operations in audit window", titles)
        self.assertLess(report.score, 1.0)

    def test_healthy_state_clean(self):
        operations = [
            {"timestamp": _ts(1),  "operation_type": "workflow", "outcome": "success"},
            {"timestamp": _ts(5),  "operation_type": "workflow", "outcome": "success"},
            {"timestamp": _ts(9),  "operation_type": "decision", "outcome": "success"},
            {"timestamp": _ts(13), "operation_type": "workflow", "outcome": "success"},
            {"timestamp": _ts(17), "operation_type": "workflow", "outcome": "success"},
            {"timestamp": _ts(21), "operation_type": "decision", "outcome": "success"},
        ]
        audit = SelfAudit(_FakeMemory(
            operations=operations,
            resource={"native_balance": 0.05, "reserve_pct": 0.2},
        ))
        report = asyncio.run(audit.run(hours=24))
        self.assertEqual(report.findings, [])
        self.assertEqual(report.score, 1.0)

    def test_healthy_state_clean_with_legacy_columns(self):
        """Audit should work when only legacy `match_type`/`result` are populated."""
        operations = [
            {"timestamp": _ts(1),  "match_type": "pve", "result": "win"},
            {"timestamp": _ts(5),  "match_type": "pve", "result": "win"},
            {"timestamp": _ts(9),  "match_type": "pvp", "result": "win"},
            {"timestamp": _ts(13), "match_type": "pve", "result": "win"},
            {"timestamp": _ts(17), "match_type": "pve", "result": "win"},
            {"timestamp": _ts(21), "match_type": "pvp", "result": "win"},
        ]
        audit = SelfAudit(_FakeMemory(
            operations=operations,
            resource={"eth_balance": 0.05, "reserve_pct": 0.2},  # legacy column
        ))
        report = asyncio.run(audit.run(hours=24))
        self.assertEqual(report.findings, [])

    def test_high_error_rate_flags(self):
        operations = [
            {"timestamp": _ts(i), "operation_type": "workflow", "outcome": "success"}
            for i in range(0, 24, 2)
        ]
        # 30 errors > threshold max(10, 24) = 24
        errors = [{"error_type": "rpc"} for _ in range(30)]
        audit = SelfAudit(_FakeMemory(operations=operations, errors=errors))
        report = asyncio.run(audit.run(hours=24))
        titles = {f.title for f in report.findings}
        self.assertIn("High error rate", titles)

    def test_decision_failure_streak_warning(self):
        operations = [
            {"timestamp": _ts(i), "operation_type": "decision", "outcome": "failure"}
            for i in range(0, 12, 2)
        ]
        audit = SelfAudit(_FakeMemory(operations=operations, failures=4))
        report = asyncio.run(audit.run(hours=24))
        titles = {f.title for f in report.findings}
        self.assertIn("Decision failure streak", titles)

    def test_low_native_critical(self):
        operations = [
            {"timestamp": _ts(i), "operation_type": "workflow", "outcome": "success"}
            for i in range(0, 24, 2)
        ]
        audit = SelfAudit(_FakeMemory(
            operations=operations,
            resource={"native_balance": 0.001, "reserve_pct": 0.5},
        ))
        report = asyncio.run(audit.run(hours=24))
        titles = {f.title for f in report.findings}
        self.assertIn("Native balance critical", titles)


if __name__ == "__main__":
    unittest.main()
