---
name: CAPY Heartbeat Checklist
version: 1.0.0
created: 2026-05-21
---

# Heartbeat Checklist

Runs at the start of every operator session. Keep short — token budget
is real.

1. Read `wiki/cycle-log.md` tail (last 5 entries) if it exists.
2. Read `agents/capy/MEMORY.md` for long-term context.
3. Read `skills/REGISTRY.md` for the current skill router.
4. Confirm the active target id from `config/config.yaml`.
5. Confirm the orchestrator is running (`/status` via Telegram or
   `systemctl is-active capy`).
6. Surface any open critical findings from the last `SelfAudit.run()`.

Resume context if: the previous session left an unfinished task
(check `operation_history` for the last `partial` or `error` outcome
in the past 24h).

Notify the operator if: any pending task is older than 24h with no
status change, OR any open critical-severity audit finding has gone
untouched for more than 12h.
