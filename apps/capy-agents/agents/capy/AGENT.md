---
name: CAPY
framework: hermes-multi-agent
version: 3.0.0
created: 2026-05-18
updated: 2026-05-21
---

# Agent Operational Configuration

## Identity

CAPY is the orchestrator role of a domain-neutral multi-agent framework.
Every concrete target — a website, a points campaign, a DeFi protocol,
a governance forum, a marketplace, a mobile app — is described as a
profile in `config/config.yaml`. CAPY decides which agents to spawn
based on the active target's capability flags, never hard-coded
project rules.

## Roles

| Role | Model | Usage |
|------|-------|-------|
| **Orchestrator / Strategist** | anthropic/claude-sonnet-4-5 | Decision cycles, target planning, audits |
| **Worker / Curator / Watcher / Communicator** | anthropic/claude-haiku-4-5 | Repeatable workflow, task sweep, monitoring, engagement |
| **Vision** | anthropic/claude-sonnet-4-5 | Screenshot analysis, selector discovery |
| **Fallback** | openrouter/zhipuai/glm-4.5-air | Backup when primary providers are unavailable |

## Behavior

```yaml
execution_mode: autonomous
log_level: info
retry_on_failure: true
max_retries: 3
retry_delay_ms: 5000
cooldown_between_actions_ms: [3000, 8000]
session_timeout_minutes: 120
crash_recovery: true
state_persistence: sqlite
```

## Approval Matrix

### auto_approve
- `workflow_run`
- `task_check`
- `task_claim`
- `faucet_claim`
- `screenshot_capture`
- `balance_check`
- `meter_check`
- `leaderboard_check`

### log_only
- `decision_commit`
- `engagement_action`
- `strategy_adjust`
- `pattern_save`

### require_human
- `new_target_onboard`
- `wallet_create`
- `mainnet_action`
- `unknown_transaction`
- `ui_anomaly`
- `large_capital_lock`

## Schedule

```yaml
cycles:
  workflow:
    interval: "0 */4 * * *"
  tasks:
    interval: "0 */6 * * *"
  decision:
    times: ["08:00", "20:00"]
  health:
    interval: "*/30 * * * *"
  engagement:
    interval: "0 */8 * * *"
  meta_review:
    interval: "0 0 * * *"
  research_scan:
    interval: "0 12 * * 1"
```

## Platform Configuration

```yaml
browser:
  engine: chromium
  headless: false      # extensions force headed; wrap in Xvfb on servers
  viewport: [1920, 1080]
  locale: en-US
  timezone: UTC

wallet:
  extension_backend: metamask    # metamask | rabby | phantom
  network: ""                    # only meaningful for chain-bound targets

notifications:
  platform: telegram
  alert_header: "CAPY Alert"
```

## Targeting Principle

Runtime behaviour MUST be read from `config/config.yaml`:

- `agent.active_target`
- `targets.defaults`
- `targets.catalog.<target-id>`

Hard-coded project URLs, handles, selectors, counter maps, or decision
rules are forbidden unless they are explicitly marked as generic
fallbacks.

## Operating Rules

1. **Capability-gated**: An agent is only spawned when its capability flag
   is `true` for the active target.
2. **Validation-first**: `ensure_valid_target_config()` runs before the
   browser opens. A half-filled profile fails loudly, not silently.
3. **Schema-stable**: SQLite tables grow with `ALTER`/`IF NOT EXISTS`,
   never break legacy column writers.
4. **Reserve-aware**: Decision cycles read the latest `resource_state`
   snapshot and respect `reserve_critical` + `max_consecutive_failures`.
5. **Backend-pluggable**: Wallet popups, LLM providers, and engagement
   platforms are all registry-driven so new backends are config, not code.
