"""Shared type definitions for the CAPY multi-agent framework.

Domain-neutral on purpose:
- `AgentName` describes the *role* of an agent, not a domain (no PvE/PvP).
- `OperationType` is open-ended; each domain registers its own categories.
- `OperationOutcome` covers any kind of success/failure terminal state.
"""

from __future__ import annotations

import enum
from datetime import datetime
from typing import Any

from pydantic import BaseModel, Field

from src.utils.time import utc_now


# --- Enums ---

class AgentName(str, enum.Enum):
    """Domain-neutral agent roles.

    Every agent in the system inherits a *role* — what kind of work it does —
    independent of the active target's domain. The orchestrator wires the
    correct subset of these roles based on the active target's capability flags.
    """

    ORCHESTRATOR = "orchestrator"
    WORKER = "worker"              # Repeatable workflow execution loops
    STRATEGIST = "strategist"      # High-stakes single decisions
    CURATOR = "curator"            # Task / quest / claim sweeps
    WATCHER = "watcher"            # Health, balance, and state monitoring
    COMMUNICATOR = "communicator"  # External engagement (social, messaging)
    RESEARCHER = "researcher"      # R&D, methodology, target onboarding


class OperationOutcome(str, enum.Enum):
    """Terminal outcome of a single operation cycle."""

    SUCCESS = "success"
    FAILURE = "failure"
    SKIPPED = "skipped"
    PARTIAL = "partial"
    ERROR = "error"


class OperationType(str, enum.Enum):
    """Top-level operation category. Free-form `subtype` lives in payload.

    `WORKFLOW` is a repeatable loop (worker territory).
    `DECISION` is a single high-stakes action (strategist territory).
    `TASK` is a checklist / quest / claim item (curator territory).
    `ENGAGEMENT` is external messaging or attention work (communicator).
    `OBSERVATION` is a passive read (watcher / researcher).
    """

    WORKFLOW = "workflow"
    DECISION = "decision"
    TASK = "task"
    ENGAGEMENT = "engagement"
    OBSERVATION = "observation"


class TaskStatus(str, enum.Enum):
    PENDING = "pending"
    IN_PROGRESS = "in_progress"
    COMPLETED = "completed"
    CLAIMED = "claimed"
    SKIPPED = "skipped"
    FAILED = "failed"


class HealthStatus(str, enum.Enum):
    HEALTHY = "healthy"
    WARNING = "warning"
    CRITICAL = "critical"


# --- Data Models ---

class CycleReport(BaseModel):
    """Summary of an agent's cycle run."""

    agent: AgentName
    started_at: datetime
    finished_at: datetime
    actions_taken: int = 0
    errors: list[str] = Field(default_factory=list)
    llm_calls: int = 0
    notes: str = ""


class OperationRecord(BaseModel):
    """Single operation record. Domain-specific detail lives in payload."""

    operation_type: OperationType
    outcome: OperationOutcome
    surface: str | None = None            # e.g. "web-app", "mobile-app", "on-chain"
    context: str | None = None            # workflow variant, quest id, counter-party
    score: float = 0.0                    # numeric reward (XP, points, $ amount)
    cost: float = 0.0                     # numeric cost (gas, entry fee, time)
    duration_seconds: float = 0.0
    payload: dict[str, Any] = Field(default_factory=dict)


class ResourceSnapshot(BaseModel):
    """Snapshot of the resources the agent monitors.

    `native_balance` and `resource_balance` are intentionally generic —
    bind them in the target profile to ETH/SOL/USD/credits/whatever.
    """

    native_balance: float = 0.0           # gas-equivalent (ETH, SOL, credits)
    resource_balance: float = 0.0         # target-specific resource (token, points)
    reserve_pct: float = 0.0              # 0–1 ratio of holdings vs total / floor
    native_sufficient: bool = True
    reserve_healthy: bool = True

    # Legacy alias slots used by historical reports.
    @property
    def eth_balance(self) -> float:        # pragma: no cover - alias
        return self.native_balance

    @property
    def micro_balance(self) -> float:      # pragma: no cover - alias
        return self.resource_balance

    @property
    def gas_sufficient(self) -> bool:      # pragma: no cover - alias
        return self.native_sufficient


# Backwards-compatible alias kept for any external import. New code should
# prefer `ResourceSnapshot`.
WalletSnapshot = ResourceSnapshot


class HealthReport(BaseModel):
    """Health check result."""

    status: HealthStatus = HealthStatus.HEALTHY
    resources: ResourceSnapshot = Field(default_factory=ResourceSnapshot)
    rpc_connected: bool = True
    recent_errors: int = 0
    consecutive_failures: int = 0
    alerts: list[str] = Field(default_factory=list)

    @property
    def wallet(self) -> ResourceSnapshot:  # pragma: no cover - alias
        """Legacy alias — historical name was `wallet`."""
        return self.resources

    @property
    def consecutive_losses(self) -> int:   # pragma: no cover - alias
        return self.consecutive_failures


# --- Inter-Agent Messages ---

class AgentMessage(BaseModel):
    """Compact message passed between agents."""

    from_agent: AgentName
    to_agent: AgentName
    msg_type: str  # task, result, error, status
    payload: dict[str, Any] = Field(default_factory=dict)
    timestamp: datetime = Field(default_factory=utc_now)

    def to_compact(self) -> str:
        """RTK-compressed string representation."""
        return (
            f"{self.from_agent.value}→{self.to_agent.value}"
            f"|{self.msg_type}|{len(self.payload)}keys"
        )
