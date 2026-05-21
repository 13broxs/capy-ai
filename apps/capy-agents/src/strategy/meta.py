"""Meta Analyzer — generic performance review across any target type.

Replaces the old PvE/PvP-specific analysis. Walks the recent
operation history, segments by `operation_type` (workflow / decision /
task / engagement), and produces:

- Outcome distribution per type
- Per-context success rate (variants, counterparties, task ids)
- Throughput / efficiency metrics from `daily_reports`
- Actionable recommendations driven by simple thresholds
"""

import json
from collections import defaultdict
from typing import Any, Iterable

from src.utils.time import utc_now


def _normalize_outcome(row: dict) -> str:
    """Return canonical outcome, mapping legacy `result` if needed."""
    legacy_map = {"win": "success", "loss": "failure", "draw": "partial"}
    outcome = row.get("outcome") or row.get("result")
    return legacy_map.get(outcome, outcome or "unknown")


def _normalize_type(row: dict) -> str:
    legacy_map = {"pve": "workflow", "pvp": "decision",
                  "quest": "task", "social": "engagement"}
    op_type = row.get("operation_type") or row.get("match_type")
    return legacy_map.get(op_type, op_type or "unknown")


class MetaAnalyzer:
    """Analyzes recent agent performance and recommends adjustments."""

    def __init__(self, memory):
        self.memory = memory

    async def weekly_review(self) -> dict:
        """Comprehensive weekly review across all operation types."""
        recent = await self.memory.get_recent_operations(limit=200)
        reports = await self.memory.get_daily_reports(days=7)

        review = {
            "period": "7d",
            "timestamp": utc_now().isoformat(),
            "by_type": self._analyze_by_type(recent),
            "by_context": self._analyze_by_context(recent),
            "efficiency": self._analyze_efficiency(reports),
            "recommendations": [],
        }

        review["recommendations"] = self._generate_recommendations(review)

        # Save as pattern.
        await self.memory.save_pattern(
            pattern_type="meta_review",
            data=json.dumps(review, default=str),
            effectiveness=review["by_type"].get("decision", {}).get("success_rate", 0),
        )

        return review

    # --- Decompositions ---

    def _analyze_by_type(self, rows: Iterable[dict]) -> dict[str, dict[str, Any]]:
        """Outcome distribution per operation_type."""
        buckets: dict[str, dict[str, int]] = defaultdict(lambda: defaultdict(int))
        for row in rows:
            op_type = _normalize_type(row)
            outcome = _normalize_outcome(row)
            buckets[op_type][outcome] += 1
            buckets[op_type]["total"] += 1

        results: dict[str, dict[str, Any]] = {}
        for op_type, counts in buckets.items():
            total = counts.get("total", 0)
            success = counts.get("success", 0)
            failure = counts.get("failure", 0) + counts.get("error", 0)
            results[op_type] = {
                "total": total,
                "success": success,
                "failure": failure,
                "partial": counts.get("partial", 0),
                "success_rate": success / total if total else 0,
            }
        return results

    def _analyze_by_context(self, rows: Iterable[dict]) -> dict[str, dict[str, Any]]:
        """Per-context success rate for workflow + decision operations."""
        out: dict[str, dict[str, Any]] = {}
        for row in rows:
            op_type = _normalize_type(row)
            if op_type not in {"workflow", "decision"}:
                continue
            context = row.get("context") or row.get("zone") or row.get("opponent") or "unknown"
            outcome = _normalize_outcome(row)
            key = f"{op_type}::{context}"
            entry = out.setdefault(key, {
                "operation_type": op_type, "context": context,
                "success": 0, "failure": 0, "score_total": 0.0,
            })
            if outcome == "success":
                entry["success"] += 1
            elif outcome in {"failure", "error"}:
                entry["failure"] += 1
            entry["score_total"] += float(row.get("score") or row.get("xp_gained", 0) or 0)

        for entry in out.values():
            total = entry["success"] + entry["failure"]
            entry["success_rate"] = entry["success"] / total if total else 0
            entry["avg_score"] = entry["score_total"] / total if total else 0
        return out

    def _analyze_efficiency(self, reports: list) -> dict[str, float]:
        """Resource & throughput efficiency from daily reports."""
        if not reports:
            return {"avg_score_per_day": 0, "avg_cost_per_day": 0,
                    "resource_efficiency": 0}

        days = len(reports)
        total_score = sum(
            float(r.get("score_gained") or r.get("xp_gained", 0) or 0)
            for r in reports
        )
        total_cost = sum(float(r.get("cost_spent", 0) or 0) for r in reports)
        eff = sum(
            float(r.get("resource_efficiency")
                  or r.get("energy_efficiency", 0) or 0)
            for r in reports
        )
        return {
            "avg_score_per_day": total_score / days,
            "avg_cost_per_day": total_cost / days,
            "resource_efficiency": eff / days,
        }

    # --- Recommendations ---

    def _generate_recommendations(self, review: dict) -> list[str]:
        recs: list[str] = []

        by_type = review.get("by_type", {})
        decision = by_type.get("decision", {})
        workflow = by_type.get("workflow", {})
        engagement = by_type.get("engagement", {})

        if decision.get("total", 0) >= 5:
            wr = decision.get("success_rate", 0)
            if wr < 0.4:
                recs.append(
                    "Decision success rate below 40% — pause decision cycles, "
                    "review counter-pick or risk gate."
                )
            elif wr > 0.7:
                recs.append(
                    "Decision success rate above 70% — comfortable to widen "
                    "daily cap for faster climb."
                )

        if workflow.get("total", 0) >= 5 and workflow.get("success_rate", 1) < 0.5:
            recs.append(
                "Workflow success rate below 50% — drop to a cheaper variant "
                "until win-rate recovers."
            )

        # Efficiency
        eff = review.get("efficiency", {}).get("resource_efficiency", 0)
        if eff < 0.7:
            recs.append(
                f"Resource efficiency at {eff:.0%} — tighten schedule so the "
                "regen budget isn't wasted."
            )

        # Per-context drill-down
        by_ctx = review.get("by_context", {})
        for entry in by_ctx.values():
            total = entry["success"] + entry["failure"]
            if total >= 5 and entry["success_rate"] < 0.45:
                recs.append(
                    f"{entry['operation_type'].title()} variant "
                    f"`{entry['context']}` success rate {entry['success_rate']:.0%} — "
                    "consider rotating to a different variant."
                )

        # Engagement only triggers if it's active.
        if engagement.get("total", 0) and engagement.get("success_rate", 1) < 0.6:
            recs.append("Engagement success rate degrading — refresh "
                        "session / cookies, then retry on next cycle.")

        if not recs:
            recs.append("Performance stable — keep current strategy.")
        return recs
