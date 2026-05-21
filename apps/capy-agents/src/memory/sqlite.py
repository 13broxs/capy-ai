"""SQLite async memory backend — persistent state for the CAPY framework.

Schema is domain-neutral on purpose:
- `operation_history`  — every action the agents take (was `match_history`)
- `task_progress`      — quest / mission / claim tracking (was `quest_progress`)
- `resource_state`     — periodic resource & balance snapshots (was `wallet_state`)
- `strategy_patterns`  — learned patterns (kept)
- `error_log`          — error stream (kept)
- `daily_reports`      — aggregated daily KPIs (generalised)
- `agent_profile`      — per-target agent state (was `agent_state`, gear stripped)

Legacy column names (`match_type`, `zone`, `opponent`, `eth_balance`,
`micro_balance`, …) are preserved as aliases so older case studies can
still be replayed during onboarding without breaking the schema.
"""

from __future__ import annotations

import aiosqlite
from datetime import date, datetime, timedelta
from pathlib import Path
from typing import Any, Optional

from src.utils.config import DATA_DIR
from src.utils.time import utc_now


SCHEMA = """
CREATE TABLE IF NOT EXISTS operation_history (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    timestamp TEXT NOT NULL,
    target_id TEXT,
    operation_type TEXT NOT NULL,        -- workflow | decision | task | engagement | observation
    surface TEXT,                        -- web-app | mobile-app | on-chain | mixed
    context TEXT,                        -- variant id, quest id, counterparty
    outcome TEXT NOT NULL,               -- success | failure | partial | skipped | error
    score REAL DEFAULT 0,                -- reward (XP / points / $ / generic)
    cost REAL DEFAULT 0,                 -- cost (gas / entry fee / time)
    duration_seconds REAL DEFAULT 0,
    payload_json TEXT,                   -- everything domain-specific lives here

    -- Legacy alias columns retained for backward compatibility.
    -- New callers should write through the `payload_json` blob.
    match_type TEXT,
    zone TEXT,
    opponent TEXT,
    my_class TEXT,
    opponent_class TEXT,
    result TEXT,
    xp_gained INTEGER DEFAULT 0,
    loot TEXT,
    drain_amount REAL,
    notes TEXT
);

CREATE TABLE IF NOT EXISTS task_progress (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    timestamp TEXT NOT NULL,
    target_id TEXT,
    task_type TEXT NOT NULL,             -- daily | weekly | milestone | one-shot | engagement
    task_name TEXT NOT NULL,
    status TEXT NOT NULL,                -- pending | in_progress | completed | claimed | failed
    reward TEXT,
    payload_json TEXT,

    -- Legacy alias columns
    quest_type TEXT,
    quest_name TEXT
);

CREATE TABLE IF NOT EXISTS resource_state (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    timestamp TEXT NOT NULL,
    target_id TEXT,
    network TEXT,
    wallet_address TEXT,
    native_balance REAL,                 -- ETH / SOL / native gas
    resource_balance REAL,               -- target-specific resource
    agent_token_balance REAL,
    total_supply REAL,
    reserve_pct REAL,
    market_cap REAL,
    leaderboard_position INTEGER,
    payload_json TEXT,

    -- Legacy alias columns
    eth_balance REAL,
    micro_balance REAL,
    notes TEXT
);

CREATE TABLE IF NOT EXISTS strategy_patterns (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    timestamp TEXT NOT NULL,
    target_id TEXT,
    pattern_type TEXT NOT NULL,
    data TEXT NOT NULL,
    effectiveness REAL,
    sample_size INTEGER DEFAULT 0,
    confidence REAL
);

CREATE TABLE IF NOT EXISTS error_log (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    timestamp TEXT NOT NULL,
    target_id TEXT,
    error_type TEXT NOT NULL,
    message TEXT NOT NULL,
    context TEXT,
    screenshot_path TEXT,
    resolved INTEGER DEFAULT 0
);

CREATE TABLE IF NOT EXISTS daily_reports (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    report_date TEXT NOT NULL,
    target_id TEXT,
    workflow_success INTEGER DEFAULT 0,
    workflow_failure INTEGER DEFAULT 0,
    decision_success INTEGER DEFAULT 0,
    decision_failure INTEGER DEFAULT 0,
    tasks_completed INTEGER DEFAULT 0,
    score_gained REAL DEFAULT 0,
    cost_spent REAL DEFAULT 0,
    resource_efficiency REAL DEFAULT 0,
    leaderboard_rank INTEGER,
    notes TEXT,

    -- Legacy alias columns
    pve_wins INTEGER DEFAULT 0,
    pve_losses INTEGER DEFAULT 0,
    pvp_wins INTEGER DEFAULT 0,
    pvp_losses INTEGER DEFAULT 0,
    xp_gained INTEGER DEFAULT 0,
    quests_completed INTEGER DEFAULT 0,
    energy_used INTEGER DEFAULT 0,
    energy_efficiency REAL DEFAULT 0,

    UNIQUE(target_id, report_date)
);

CREATE TABLE IF NOT EXISTS agent_profile (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    timestamp TEXT NOT NULL,
    target_id TEXT,
    profile_name TEXT,
    profile_address TEXT,
    level INTEGER DEFAULT 1,
    score INTEGER DEFAULT 0,
    payload_json TEXT
);

CREATE INDEX IF NOT EXISTS idx_op_timestamp ON operation_history(timestamp);
CREATE INDEX IF NOT EXISTS idx_op_type ON operation_history(operation_type);
CREATE INDEX IF NOT EXISTS idx_op_target ON operation_history(target_id);
CREATE INDEX IF NOT EXISTS idx_task_timestamp ON task_progress(timestamp);
CREATE INDEX IF NOT EXISTS idx_task_status ON task_progress(status);
CREATE INDEX IF NOT EXISTS idx_resource_timestamp ON resource_state(timestamp);
CREATE INDEX IF NOT EXISTS idx_resource_target ON resource_state(target_id);
CREATE INDEX IF NOT EXISTS idx_error_timestamp ON error_log(timestamp);
CREATE INDEX IF NOT EXISTS idx_daily_date ON daily_reports(report_date);
"""


# Map legacy `match_type` values to canonical `operation_type` so legacy
# callers and queries keep working without manual rewrites.
_LEGACY_OPERATION_MAP = {
    "pve": "workflow",
    "pvp": "decision",
    "quest": "task",
    "social": "engagement",
}

_LEGACY_OUTCOME_MAP = {
    "win": "success",
    "loss": "failure",
    "draw": "partial",
}


class MemoryBackend:
    """Async SQLite memory backend for the CAPY framework."""

    def __init__(self, db_path: str | None = None):
        self.db_path = db_path or str(DATA_DIR / "capy.db")
        self._db: Optional[aiosqlite.Connection] = None

    async def connect(self):
        Path(self.db_path).parent.mkdir(parents=True, exist_ok=True)
        self._db = await aiosqlite.connect(self.db_path)
        self._db.row_factory = aiosqlite.Row
        await self._db.executescript(SCHEMA)
        await self._db.commit()

    async def close(self):
        if self._db:
            await self._db.close()

    # === Operation history (formerly match_history) ===

    async def record_operation(
        self,
        operation_type: str,
        outcome: str,
        *,
        target_id: str | None = None,
        surface: str | None = None,
        context: str | None = None,
        score: float = 0.0,
        cost: float = 0.0,
        duration_seconds: float = 0.0,
        payload: dict[str, Any] | None = None,
        **legacy: Any,
    ) -> int:
        import json
        canonical_type = _LEGACY_OPERATION_MAP.get(operation_type, operation_type)
        canonical_outcome = _LEGACY_OUTCOME_MAP.get(outcome, outcome)
        payload_json = json.dumps(payload) if payload else None

        # Legacy compatibility: callers may still pass match-specific fields.
        zone = legacy.get("zone")
        opponent = legacy.get("opponent")
        my_class = legacy.get("my_class")
        opponent_class = legacy.get("opponent_class")
        xp_gained = legacy.get("xp_gained", 0)
        loot = legacy.get("loot")
        drain_amount = legacy.get("drain_amount")
        notes = legacy.get("notes")

        cursor = await self._db.execute(
            """
            INSERT INTO operation_history (
                timestamp, target_id, operation_type, surface, context,
                outcome, score, cost, duration_seconds, payload_json,
                match_type, zone, opponent, my_class, opponent_class,
                result, xp_gained, loot, drain_amount, notes
            ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
            """,
            (
                utc_now().isoformat(), target_id, canonical_type, surface,
                context or zone or opponent, canonical_outcome, score, cost,
                duration_seconds, payload_json,
                operation_type, zone, opponent, my_class, opponent_class,
                outcome, xp_gained, loot, drain_amount, notes,
            ),
        )
        await self._db.commit()
        return cursor.lastrowid

    # Backwards-compatible alias used by historical callers and case studies.
    async def record_match(self, match_type: str, result: str, **kwargs) -> int:
        return await self.record_operation(
            operation_type=match_type,
            outcome=result,
            context=kwargs.get("zone") or kwargs.get("opponent"),
            score=float(kwargs.get("xp_gained", 0) or 0),
            cost=float(kwargs.get("drain_amount") or 0),
            **kwargs,
        )

    async def get_operations_today(self, operation_type: str | None = None) -> list:
        today = utc_now().strftime("%Y-%m-%d")
        if operation_type:
            canonical = _LEGACY_OPERATION_MAP.get(operation_type, operation_type)
            cursor = await self._db.execute(
                "SELECT * FROM operation_history "
                "WHERE timestamp >= ? AND (operation_type = ? OR match_type = ?) "
                "ORDER BY timestamp",
                (today, canonical, operation_type),
            )
        else:
            cursor = await self._db.execute(
                "SELECT * FROM operation_history WHERE timestamp >= ? "
                "ORDER BY timestamp",
                (today,),
            )
        return [dict(row) for row in await cursor.fetchall()]

    # Legacy alias.
    async def get_matches_today(self, match_type: str = None) -> list:
        return await self.get_operations_today(match_type)

    async def get_recent_operations(self, limit: int = 10) -> list:
        cursor = await self._db.execute(
            "SELECT * FROM operation_history ORDER BY timestamp DESC LIMIT ?",
            (limit,),
        )
        return [dict(row) for row in await cursor.fetchall()]

    # Legacy alias.
    async def get_recent_matches(self, limit: int = 10) -> list:
        return await self.get_recent_operations(limit)

    async def get_consecutive_failures(self, operation_type: str = "decision") -> int:
        canonical = _LEGACY_OPERATION_MAP.get(operation_type, operation_type)
        cursor = await self._db.execute(
            "SELECT outcome, result FROM operation_history "
            "WHERE operation_type = ? OR match_type = ? "
            "ORDER BY timestamp DESC LIMIT 10",
            (canonical, operation_type),
        )
        count = 0
        for row in await cursor.fetchall():
            outcome = row["outcome"] or _LEGACY_OUTCOME_MAP.get(row["result"], row["result"])
            if outcome in {"failure", "error"}:
                count += 1
            else:
                break
        return count

    # Legacy alias.
    async def get_consecutive_losses(self) -> int:
        return await self.get_consecutive_failures("decision")

    async def did_operation_today(self, operation_type: str) -> bool:
        return len(await self.get_operations_today(operation_type)) > 0

    # Legacy aliases used by older agents and tests.
    async def did_pve_today(self) -> bool:
        return await self.did_operation_today("workflow")

    async def did_pvp_today(self) -> bool:
        return await self.did_operation_today("decision")

    # === Resource state (formerly wallet_state) ===

    async def save_resource_state(self, **kwargs):
        import json
        payload = kwargs.get("payload")
        payload_json = json.dumps(payload) if payload else None

        await self._db.execute(
            """
            INSERT INTO resource_state (
                timestamp, target_id, network, wallet_address,
                native_balance, resource_balance, agent_token_balance,
                total_supply, reserve_pct, market_cap, leaderboard_position,
                payload_json, eth_balance, micro_balance, notes
            ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
            """,
            (
                utc_now().isoformat(),
                kwargs.get("target_id"), kwargs.get("network"),
                kwargs.get("wallet_address"),
                kwargs.get("native_balance") or kwargs.get("eth_balance"),
                kwargs.get("resource_balance") or kwargs.get("micro_balance"),
                kwargs.get("agent_token_balance"), kwargs.get("total_supply"),
                kwargs.get("reserve_pct"), kwargs.get("market_cap"),
                kwargs.get("leaderboard_position"), payload_json,
                kwargs.get("eth_balance") or kwargs.get("native_balance"),
                kwargs.get("micro_balance") or kwargs.get("resource_balance"),
                kwargs.get("notes"),
            ),
        )
        await self._db.commit()

    # Legacy alias.
    async def save_wallet_state(self, **kwargs):
        await self.save_resource_state(**kwargs)

    async def get_latest_resource_state(self) -> Optional[dict]:
        cursor = await self._db.execute(
            "SELECT * FROM resource_state ORDER BY timestamp DESC LIMIT 1"
        )
        row = await cursor.fetchone()
        return dict(row) if row else None

    # Legacy alias.
    async def get_latest_wallet_state(self) -> Optional[dict]:
        return await self.get_latest_resource_state()

    # === Task progress (formerly quest_progress) ===

    async def record_task(self, task_type: str, task_name: str, status: str,
                          reward: str | None = None, *, target_id: str | None = None,
                          payload: dict[str, Any] | None = None):
        import json
        payload_json = json.dumps(payload) if payload else None
        await self._db.execute(
            """INSERT INTO task_progress (
                timestamp, target_id, task_type, task_name, status, reward,
                payload_json, quest_type, quest_name
            ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)""",
            (
                utc_now().isoformat(), target_id, task_type, task_name, status,
                reward, payload_json, task_type, task_name,
            ),
        )
        await self._db.commit()

    # Legacy alias.
    async def record_quest(self, quest_type: str, quest_name: str, status: str,
                           reward: str | None = None):
        await self.record_task(quest_type, quest_name, status, reward)

    async def get_tasks_today(self) -> list:
        today = utc_now().strftime("%Y-%m-%d")
        cursor = await self._db.execute(
            "SELECT * FROM task_progress WHERE timestamp >= ? ORDER BY timestamp",
            (today,),
        )
        return [dict(row) for row in await cursor.fetchall()]

    # Legacy alias.
    async def get_quests_today(self) -> list:
        return await self.get_tasks_today()

    # === Error log ===

    async def log_error(self, error_type: str, message: str,
                        context: str | None = None,
                        screenshot_path: str | None = None,
                        target_id: str | None = None):
        await self._db.execute(
            """INSERT INTO error_log
               (timestamp, target_id, error_type, message, context, screenshot_path)
               VALUES (?, ?, ?, ?, ?, ?)""",
            (
                utc_now().isoformat(), target_id, error_type, message,
                context, screenshot_path,
            ),
        )
        await self._db.commit()

    async def get_recent_errors(self, hours: int = 1) -> list:
        since = (utc_now() - timedelta(hours=hours)).isoformat()
        cursor = await self._db.execute(
            "SELECT * FROM error_log WHERE timestamp >= ? ORDER BY timestamp DESC",
            (since,),
        )
        return [dict(row) for row in await cursor.fetchall()]

    # === Daily reports ===

    async def save_daily_report(self, **kwargs):
        today = date.today().isoformat()
        target_id = kwargs.get("target_id")
        await self._db.execute(
            """INSERT OR REPLACE INTO daily_reports (
                report_date, target_id,
                workflow_success, workflow_failure,
                decision_success, decision_failure,
                tasks_completed, score_gained, cost_spent,
                resource_efficiency, leaderboard_rank, notes,
                pve_wins, pve_losses, pvp_wins, pvp_losses,
                xp_gained, quests_completed, energy_used, energy_efficiency
            ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)""",
            (
                today, target_id,
                kwargs.get("workflow_success", kwargs.get("pve_wins", 0)),
                kwargs.get("workflow_failure", kwargs.get("pve_losses", 0)),
                kwargs.get("decision_success", kwargs.get("pvp_wins", 0)),
                kwargs.get("decision_failure", kwargs.get("pvp_losses", 0)),
                kwargs.get("tasks_completed", kwargs.get("quests_completed", 0)),
                kwargs.get("score_gained", kwargs.get("xp_gained", 0)),
                kwargs.get("cost_spent", 0),
                kwargs.get("resource_efficiency", kwargs.get("energy_efficiency", 0)),
                kwargs.get("leaderboard_rank"), kwargs.get("notes"),
                kwargs.get("pve_wins", kwargs.get("workflow_success", 0)),
                kwargs.get("pve_losses", kwargs.get("workflow_failure", 0)),
                kwargs.get("pvp_wins", kwargs.get("decision_success", 0)),
                kwargs.get("pvp_losses", kwargs.get("decision_failure", 0)),
                kwargs.get("xp_gained", kwargs.get("score_gained", 0)),
                kwargs.get("quests_completed", kwargs.get("tasks_completed", 0)),
                kwargs.get("energy_used", 0),
                kwargs.get("energy_efficiency", kwargs.get("resource_efficiency", 0)),
            ),
        )
        await self._db.commit()

    async def get_daily_reports(self, days: int = 7) -> list:
        cursor = await self._db.execute(
            "SELECT * FROM daily_reports ORDER BY report_date DESC LIMIT ?",
            (days,),
        )
        return [dict(row) for row in await cursor.fetchall()]

    # === Strategy patterns ===

    async def save_pattern(self, pattern_type: str, data: str,
                           effectiveness: float | None = None,
                           sample_size: int = 0,
                           confidence: float | None = None,
                           target_id: str | None = None):
        await self._db.execute(
            """INSERT INTO strategy_patterns
               (timestamp, target_id, pattern_type, data, effectiveness,
                sample_size, confidence)
               VALUES (?, ?, ?, ?, ?, ?, ?)""",
            (
                utc_now().isoformat(), target_id, pattern_type, data,
                effectiveness, sample_size, confidence,
            ),
        )
        await self._db.commit()

    async def get_last_action_time(self) -> Optional[datetime]:
        cursor = await self._db.execute(
            "SELECT timestamp FROM operation_history ORDER BY timestamp DESC LIMIT 1"
        )
        row = await cursor.fetchone()
        if row:
            return datetime.fromisoformat(row["timestamp"])
        return None
