# CAPY — Changelog

## v3.0.0 — Globalized (2026-05-21)

### Theme
Multi-agent framework yang **tidak fokus pada satu proyek atau satu jenis
proyek**. Semua residu domain-specific dihapus, capability flags
dinetralkan, dan struktur tetap utuh + diperdalam dengan dokumentasi
methodology archetypes.

### Added

- `src/agents/{worker,strategist,curator,communicator}.py` —
  domain-neutral agent rewrites.
- `src/agents/__init__.py` — re-exports + backwards-compatible aliases.
- `src/utils/errors.TargetConfigError` — promoted dari `targets.py`.
- `chain_family` enum (`none | evm | solana | cosmos | bitcoin`) +
  `surface` enum (`web-app | mobile-app | mixed | on-chain`).
- `WALLET_BACKENDS` registry: `metamask`, `rabby`, `phantom` (Solana),
  extendable via dict.
- `scripts/install_wallet_extension.sh` — wallet-extension installer
  yang menerima nama backend sebagai argumen (replacing `install_metamask.sh`).
- LLM providers: Together AI + Google Gemini (OpenAI-compatible),
  total 9 providers.
- `knowledge-base/archetypes/` — 12 methodology archetype documents
  (gameplay-progression, points-farming, competitive-grind,
  transaction-volume, governance-participation, marketplace-activity,
  infrastructure-usage, identity-reputation, social-verification,
  referral-loop, collectible-progression, mobile-app-ops).
- `knowledge-base/strategies/decision-framing.md`,
  `workflow-throughput.md`, `resource-management.md` — generic
  strategy docs replacing combat-specific notes.
- `agents/capy/HEARTBEAT.md`, `TOOLS.md`, `ROUTING.md` — additional
  operator-prompt files inspired by SUPERAGENT v2.

### Changed

- Package + dir name: `phantom-testnet-grinder` → `capy-multi-agent` (dir
  `apps/testnet-grinder/` → `apps/capy-agents/`).
- Agent rename:
  - `GrinderAgent` (PvE) → `WorkerAgent` (workflow loop)
  - `FighterAgent` (PvP) → `StrategistAgent` (high-stakes decision)
  - `QuesterAgent`        → `CuratorAgent` (task sweep)
  - `SocializerAgent`     → `CommunicatorAgent` (engagement)
  - `WatcherAgent`        → unchanged (already neutral)
- Orchestrator rename: `PhantomOrchestrator` → `CapyOrchestrator`,
  `PhantomScheduler` → `CapyScheduler`.
- Capability flag rename:
  `pve/pvp/quests/social` → `workflow/decision/tasks/engagement`.
  Aliases auto-translated at load time so legacy configs still run.
- SQLite schema generalised:
  `match_history`   → `operation_history` (`operation_type`, `surface`,
                      `context`, `outcome`, `score`, `cost`, `payload_json`),
  `wallet_state`    → `resource_state` (`native_balance`, `resource_balance`),
  `quest_progress`  → `task_progress` (`task_type`, `task_name`),
  `agent_state`     → `agent_profile` (gear / stats / stress dropped, payload-driven),
  `daily_reports`   → generalised columns (`workflow_success`, `decision_success`,
                       `tasks_completed`, `score_gained`, `cost_spent`).
  Legacy columns retained + populated by writers for backward-compat replay.
- `MatchType.PVE/PVP` → `OperationType.WORKFLOW/DECISION/TASK/ENGAGEMENT/OBSERVATION`.
- `StrategyEngine`:
  - `select_zone(...)`         → `select_workflow_variant(...)`
  - `select_combat_class(...)` → `select_counter(...)`
  - `should_pvp(...)`          → `should_execute_decision(...)`
  - `evaluate_gear(...)`       → `evaluate_drop(...)`
  - `select_trait(...)`        → `score_options(...)`
  - `calculate_ev(...)`        parameterised: `(p_win, exposure, win_reward, loss_cost_factor)`.
  All previous method names retained as thin aliases.
- `MetaAnalyzer`: domain-neutral `_analyze_by_type`, `_analyze_by_context`,
  `_analyze_efficiency` walking `operation_type` + `context`.
- `SelfAudit`: layer titles + suggestions reworded
  ("decision streak", "resource posture", "operations in audit window").
- `WalletManager`: backend-driven selectors. `SELECTORS` retained as
  property for legacy callers.
- `BrowserHarness`: extension loading accepts both `extension_path`
  (single) and `extensions: [...]` (list).
- `TelegramNotifier`: configurable alert header (`ALERT_HEADER` env or
  constructor arg).
- `CapyOrchestrator.run_report_cycle` writes neutral wording
  ("Workflow / Decision / Tasks / Reserve / Score").
- `TelegramInterface` accepts canonical commands (`/workflow`,
  `/decision`, `/tasks`, `/engagement`) AND legacy aliases (`/pve`,
  `/pvp`, `/quest`, `/social`).
- Validation gates: chain-bound checks (`network`, RPC) only run when
  `chain_family != "none"`. Mobile-app surface skips browser selector
  validation.

### Removed

- `scripts/setup_ssh_pubkey.sh` — server hardening, unrelated to the
  framework.
- `scripts/install_metamask.sh` — replaced by
  `install_wallet_extension.sh`.
- `hermes-skills/phantom/phantom-pve/SKILL.md` — domain-specific.
- Hardcoded counter map `{AGI:INT, STR:AGI, VIT:STR, INT:VIT}` and
  ZONE_DATA fixtures (`rugville`/`snipebot`/`ponzi`/`failed-launchpad`)
  from skill docs.
- Hardcoded `discord.gg/microfun` from communicator tool doc.
- `agents/phantom/...` paths (renamed → `agents/capy/...`).

### Migration notes

- **Configs**: `agent.active_target` still works exactly the same way.
  Legacy capability names (`pve/pvp/quests/social`) are auto-translated;
  prefer the canonical names in new profiles.
- **Code imports**: every legacy class / function name is re-exported
  as an alias, so no immediate code change is required. New code should
  prefer the canonical names.
- **Memory replay**: existing SQLite databases work — new columns are
  added with `IF NOT EXISTS` and legacy column writes are preserved.
- **Tests**: 71 tests in v2.7 → all rewritten / extended; CAPY v3.0
  ships 70+ tests covering the renamed surface plus archetype docs.

---

## v2.7.0 — broad-spectrum R&D methodology archetypes (2026-05-21)

### Added
- Governance, marketplace, infrastructure, and identity/reputation
  methodology heuristics.
- Interaction traits in executor blueprints so the Executor can
  distinguish stateful, async-proof, snapshot-sensitive, or
  capital-locking flows.
- Extra tests covering non-GameFi targets like governance and
  infrastructure usage.

### Changed
- R&D framing is now explicitly cross-target rather than leaning on
  GameFi as the default mental model.
- Supplied-target analysis spans gameplay, quests, DeFi, governance,
  marketplace, infra, identity, and social flows.

## v2.6.0 — sharper R&D executor methodology handoff (2026-05-21)

### Added
- Execution blueprints translating R&D findings into Executor
  workstreams, validation steps, selector priorities, interaction
  traits, and risk flags.
- Surface classification for web-app, mobile-app, and mixed
  interaction models.
- Richer methodology heuristics across gameplay, governance,
  marketplace, infrastructure, identity, DeFi, and mobile flows.

## v2.5.0 — smarter R&D methodology analysis (2026-05-21)

### Added
- `src/research/methodology.py` for signal extraction, hypothesis
  ranking, surface classification, and executor blueprint generation.
- Tests covering search query generation, methodology synthesis, and
  GameFi/mobile executor planning.

### Changed
- R&D skill behaves like a supplied-target methodology analyst, not a
  simple link collector.

## v2.4.0 — fail-fast target validation (2026-05-21)

### Changed
- Active target config validated before browser/tool startup; blank
  templates fail loudly instead of running as silent no-ops.
- Runtime network selection taken from the active target profile and
  passed into RPC / faucet tools.
- Scheduler accepts merged per-target schedule overrides.

### Fixed
- New target onboarding no longer silently succeeds with missing home
  URL, missing stat names, or disabled template profiles.

## v2.3.0 — capability-gated target runtime (2026-05-21)

### Changed
- Added target capability flags (`pve`, `pvp`, `quests`, `social`) so
  agent registration and scheduler wiring follow the active profile.
- Added flow settings (`scenario_steps`, `boss_round_limit`) and
  configurable stat names per target.
- Main runtime logs active target type and chain family.

### Fixed
- Removed remaining hidden gameplay assumptions from runtime setup by
  not spawning unsupported agents/cycles.

## v2.2.0 — generic target refactor (2026-05-21)

### Changed
- Runtime target selection moved to `config/config.yaml` via
  `targets.defaults` + `targets.catalog`.
- Removed hard-coded project URL / selector / social handle usage from
  core agents.
- Default configuration is `generic-evm-template`, not a live
  single-project target.

### Fixed
- `WatcherAgent` stores the configured target resource balance for
  downstream strategy decisions.
- Social scheduler respects the configured interval.

## v2.1.0 — structural cleanup + capability layer (2026-05-21)

### Summary
v2.0 → v2.1 is a structural cleanup + capability layer:
- Removed ~30 dead/duplicate source files.
- Added multi-provider LLM client (Anthropic native, OpenAI,
  OpenRouter, Groq, DeepSeek, Kimi, OpenCode Go).
- Added encrypted v3 keystore — `WALLET_PRIVATE_KEY` no longer
  required in `.env`.
- Added structured error types, async retry, RPC URL fallback,
  decimal-correct token balances.
- Added x1-style self-audit (`src/strategy/audit.py`) and x3-style
  debug payload (`src/utils/debug.py`).
- Added SUPERAGENT-style 3-block cycle log (`wiki/cycle-log.md`).
- Fixed system-prompt loader path bug (was reading from non-existent
  `docs/agents/...`).
- Test suite grew from ~35 → 71 tests.
