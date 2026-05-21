---
name: CAPY Memory Schema
version: 3.0.0
backend: sqlite
location: ./data/capy.db
created: 2026-05-18
updated: 2026-05-21
---

# Memory Architecture

## Overview

CAPY persists every meaningful agent action to a SQLite database. The
schema is **domain-neutral on purpose** — there are no PvE / PvP /
gear / XP columns at the top level; everything domain-specific lives
in `payload_json` blobs. Legacy column names from earlier PHANTOM
versions are retained and dual-written so historical case studies can
still be replayed.

## Short-Term Memory (In-Session)

Volatile state held in RAM during active operation:

```python
class SessionState:
    current_page: str              # Current URL / page identifier
    active_cooldowns: dict         # {action: expires_at}
    pending_tasks: list            # Tasks identified but not yet completed
    last_action_time: datetime
    last_screenshot: bytes
    current_target: str            # Active target identifier
    wallet_connected: bool
    error_count: int               # Errors this session (reset on success)
```

## Long-Term Memory (Persistent SQLite)

### Table: operation_history

Every action the agents take. Domain-specific detail lives in
`payload_json` so the table never needs a schema migration when you
onboard a new target type.

```sql
CREATE TABLE operation_history (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    timestamp TEXT NOT NULL,
    target_id TEXT,
    operation_type TEXT NOT NULL,        -- workflow | decision | task | engagement | observation
    surface TEXT,                        -- web-app | mobile-app | on-chain | mixed
    context TEXT,                        -- variant id / quest id / counterparty
    outcome TEXT NOT NULL,               -- success | failure | partial | skipped | error
    score REAL DEFAULT 0,                -- reward (XP / points / $ / generic)
    cost REAL DEFAULT 0,                 -- cost (gas / entry fee / time)
    duration_seconds REAL DEFAULT 0,
    payload_json TEXT,

    -- Legacy alias columns retained for backward-compat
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
```

Indices: `(timestamp)`, `(operation_type)`, `(target_id)`.

### Table: task_progress

Quests, missions, claims, daily check-ins, governance vote receipts,
marketplace listing renewals — anything that has a discrete "state
machine of progress".

```sql
CREATE TABLE task_progress (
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
```

### Table: resource_state

Periodic snapshots of the agent's resource posture. `native_balance`
covers gas / SOL / credits; `resource_balance` covers the
target-specific resource that matters for decision gating.

```sql
CREATE TABLE resource_state (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    timestamp TEXT NOT NULL,
    target_id TEXT,
    network TEXT,
    wallet_address TEXT,
    native_balance REAL,
    resource_balance REAL,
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
```

### Table: strategy_patterns

Patterns the agents learn from history.

```sql
CREATE TABLE strategy_patterns (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    timestamp TEXT NOT NULL,
    target_id TEXT,
    pattern_type TEXT NOT NULL,          -- counter | variant | meta | timing | risk
    data TEXT NOT NULL,                  -- JSON blob
    effectiveness REAL,
    sample_size INTEGER DEFAULT 0,
    confidence REAL
);
```

### Table: agent_profile

Per-target snapshot of the agent's on-target profile. Replaces
`agent_state` from earlier versions. Gear / class / stress slots were
intentionally removed; profile attributes live in `payload_json` so
each target type can attach what it actually needs.

```sql
CREATE TABLE agent_profile (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    timestamp TEXT NOT NULL,
    target_id TEXT,
    profile_name TEXT,
    profile_address TEXT,
    level INTEGER DEFAULT 1,
    score INTEGER DEFAULT 0,
    payload_json TEXT
);
```

### Table: error_log

Every error worth keeping for post-mortem.

```sql
CREATE TABLE error_log (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    timestamp TEXT NOT NULL,
    target_id TEXT,
    error_type TEXT NOT NULL,            -- ui_not_found | tx_failed | timeout | etc
    message TEXT NOT NULL,
    context TEXT,
    screenshot_path TEXT,
    resolved INTEGER DEFAULT 0
);
```

### Table: daily_reports

Aggregated daily KPIs. Both canonical and legacy columns are kept so
older dashboards keep rendering.

```sql
CREATE TABLE daily_reports (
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
```

## Learning Rules

```python
LEARNING_RULES = {
    # After N failures with same variant → flag for review
    "failure_streak_threshold": 5,

    # After N wins against same counterparty archetype → mark reliable counter
    "counter_confidence_threshold": 3,

    # Reserve health → auto-pause decision cycles
    "decision_pause_threshold": 0.10,

    # Resource waste detection
    "throughput_waste_alert": True,

    # Meta-shift detection
    "meta_shift_window_days": 7,
    "meta_shift_threshold": 0.3,

    # Variant efficiency
    "variant_efficiency_min_samples": 10,

    # Pattern confidence floor
    "min_confidence_to_act": 0.65,
    "min_samples_for_confidence": 5,
}
```

## Common Memory Queries

```python
# Best variant for current resource level (per target).
SELECT context AS variant, AVG(score) as avg_score,
       COUNT(*) AS runs,
       SUM(CASE WHEN outcome='success' THEN 1 ELSE 0 END) AS wins
FROM operation_history
WHERE target_id='target-id' AND operation_type='workflow'
GROUP BY variant
ORDER BY avg_score DESC;

# Decision success rate by chosen counter vs counterparty class.
SELECT json_extract(payload_json, '$.choice') AS my_choice,
       json_extract(payload_json, '$.counterparty_stat') AS opp_stat,
       COUNT(*) AS matches,
       SUM(CASE WHEN outcome='success' THEN 1 ELSE 0 END) * 1.0 / COUNT(*) AS winrate
FROM operation_history
WHERE target_id='target-id' AND operation_type='decision'
GROUP BY my_choice, opp_stat
HAVING matches >= 3;

# Reserve trend (last 7 days, per target).
SELECT DATE(timestamp) AS day, AVG(reserve_pct) AS avg_reserve
FROM resource_state
WHERE target_id='target-id' AND timestamp > datetime('now', '-7 days')
GROUP BY day ORDER BY day;
```

## Data Retention

```yaml
retention:
  operation_history: forever       # Never delete — core learning data
  task_progress: 90_days
  resource_state: 30_days          # Aggregate older snapshots
  strategy_patterns: forever
  error_log: 30_days
  daily_reports: forever
  agent_profile: forever

backup:
  frequency: daily
  location: ./data/backups/
  format: sqlite_dump
  keep_last: 7
```
