"""x1-style self-audit protocol (SUPERAGENT integration), generalised.

Different from `MetaAnalyzer` in `strategy/meta.py`: meta focuses on
target performance, this focuses on the AGENT itself — is it executing
correctly, is anything operationally degrading, what should the
operator know about right now.

Audit layers:
- Layer 1 (output): are operations actually being recorded?
- Layer 2 (execution stability): error rate per hour
- Layer 3 (resource posture): native + reserve health
- Layer 4 (decision streak): consecutive failures suggesting tilt
"""

from __future__ import annotations

from dataclasses import dataclass, asdict
from datetime import datetime, timedelta
from typing import Any

from src.utils.time import utc_now


@dataclass
class AuditFinding:
    severity: str   # "info" | "warn" | "crit"
    layer: str      # "output" | "execution" | "resources" | "decision"
    title: str
    detail: str
    suggestion: str = ""


@dataclass
class AuditReport:
    started_at: str
    period_hours: int
    findings: list[AuditFinding]
    score: float            # 0–1, higher = healthier

    def to_dict(self) -> dict[str, Any]:
        return {
            "started_at": self.started_at,
            "period_hours": self.period_hours,
            "score": self.score,
            "findings": [asdict(f) for f in self.findings],
        }


class SelfAudit:
    """Run an x1-style audit over recent memory snapshots."""

    def __init__(self, memory):
        self.memory = memory

    async def run(self, hours: int = 24) -> AuditReport:
        findings: list[AuditFinding] = []

        # --- Layer 1: Output (operations recorded in window) ---
        recent = await self.memory.get_recent_operations(limit=200)
        cutoff = utc_now() - timedelta(hours=hours)
        in_window = [
            r for r in recent
            if _parse_ts(r.get("timestamp")) and _parse_ts(r["timestamp"]) >= cutoff
        ]
        if not in_window:
            findings.append(AuditFinding(
                severity="crit", layer="output",
                title="No operations in audit window",
                detail=f"No agent actions recorded in last {hours}h.",
                suggestion="Check scheduler, browser, and target wallet are all live.",
            ))
        elif len(in_window) < max(1, hours // 4):
            findings.append(AuditFinding(
                severity="warn", layer="output",
                title="Sub-baseline operation count",
                detail=(
                    f"Only {len(in_window)} operations in {hours}h "
                    f"(baseline ≈ {hours // 4})."
                ),
                suggestion="Inspect skipped cycles in logs.",
            ))

        # --- Layer 2: Execution stability (error rate) ---
        recent_errors = await self.memory.get_recent_errors(hours=hours)
        if len(recent_errors) > max(10, hours):
            findings.append(AuditFinding(
                severity="crit", layer="execution",
                title="High error rate",
                detail=(
                    f"{len(recent_errors)} errors in {hours}h "
                    f"(threshold: {max(10, hours)})."
                ),
                suggestion="Run x3 debug payload, inspect last screenshots.",
            ))
        elif len(recent_errors) > max(5, hours // 2):
            findings.append(AuditFinding(
                severity="warn", layer="execution",
                title="Elevated error rate",
                detail=f"{len(recent_errors)} errors in {hours}h.",
            ))

        # --- Layer 3: Resource posture ---
        resource = await self.memory.get_latest_resource_state() or {}
        native = float(resource.get("native_balance") or resource.get("eth_balance") or 0)
        reserve = float(resource.get("reserve_pct") or 0)
        if native and native < 0.005:
            findings.append(AuditFinding(
                severity="crit", layer="resources",
                title="Native balance critical",
                detail=f"Native balance {native:.4f}",
                suggestion="Auto-claim faucet or top up manually.",
            ))
        if reserve and reserve < 0.08:
            findings.append(AuditFinding(
                severity="warn", layer="resources",
                title="Reserve below safety threshold",
                detail=f"Reserve {reserve:.1%}",
                suggestion="Pause decision cycles, rebuild via cheap workflows.",
            ))

        # --- Layer 4: Decision-streak posture ---
        try:
            failures = await self.memory.get_consecutive_failures()
        except Exception:
            failures = 0
        if failures >= 3:
            findings.append(AuditFinding(
                severity="warn", layer="decision",
                title="Decision failure streak",
                detail=f"{failures} consecutive decision failures.",
                suggestion="Review counter-pick or pause decision cycles.",
            ))

        return AuditReport(
            started_at=utc_now().isoformat(),
            period_hours=hours,
            findings=findings,
            score=_score_findings(findings),
        )


def _parse_ts(s: str | None) -> datetime | None:
    if not s:
        return None
    try:
        return datetime.fromisoformat(s)
    except (TypeError, ValueError):
        return None


def _score_findings(findings: list[AuditFinding]) -> float:
    """Health score in [0, 1]. Crit −0.3, warn −0.1, info −0.02."""
    if not findings:
        return 1.0
    score = 1.0
    for f in findings:
        score -= {"crit": 0.3, "warn": 0.1, "info": 0.02}.get(f.severity, 0.05)
    return max(0.0, round(score, 2))
