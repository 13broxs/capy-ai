# CAPY — Audit Trail

Catatan: file ini menjelaskan **alasan** setiap perubahan struktural di setiap versi.
Detail file-by-file diff hidup di `CHANGELOG.md`.

---

## v3.0.0 — Globalized (2026-05-21)

### Konteks

Versi 2.x (PHANTOM Testnet Grinder) sudah mengarah ke "generic browser-driven
target" tapi masih membawa domain leak: nama kelas (`Grinder`/`Fighter`),
nomenklatur PvE/PvP, hardcoded counter-pick (VIT/STR/AGI/INT), zone fixtures
spesifik (rugville/snipebot/ponzi/failed-launchpad), gear/loot/stress, Discord
invite spesifik project, `setup_ssh_pubkey.sh`, `install_metamask.sh`, dan
schema SQLite yang menggunakan `match_history` / `wallet_state`.

User goal eksplisit di v3.0: **multi-agent framework yang tidak fokus pada 1
proyek ataupun 1 jenis proyek**. Audit ini menutup gap tersebut.

### Findings

| # | Area | Status v2.7 | Aksi v3.0 |
|---|------|-------------|-----------|
| F1 | Project codename | `PHANTOM Testnet Grinder` di nama paket + dir | Rename → `CAPY Multi-Agent Framework`, dir → `apps/capy-agents/` |
| F2 | Agent kelas | `GrinderAgent`/`FighterAgent`/`QuesterAgent`/`SocializerAgent` | `WorkerAgent`/`StrategistAgent`/`CuratorAgent`/`CommunicatorAgent` + alias compat |
| F3 | Capability flags | `pve`/`pvp`/`quests`/`social` | `workflow`/`decision`/`tasks`/`engagement` + auto-alias mapping |
| F4 | Strategy hardcode | counter map VIT/STR/AGI/INT, evaluate_gear, calculate_ev | Generalised: counter_map dari target profile, evaluate_drop (asset agnostic), calculate_ev parameterised (exposure + win_reward + loss_cost_factor) |
| F5 | Memory schema | `match_history`, `wallet_state`, `quest_progress`, `agent_state` w/ gear | `operation_history`, `resource_state`, `task_progress`, `agent_profile` (no gear). Legacy aliases preserved untuk replay case study |
| F6 | OperationType enum | `MatchType.PVE/PVP` | `OperationType.WORKFLOW/DECISION/TASK/ENGAGEMENT/OBSERVATION` |
| F7 | Wallet backend | MetaMask Flask hardcoded | Pluggable: `WALLET_BACKENDS` registry (metamask / rabby / phantom-solana / extendable), backend selectable via env atau config |
| F8 | scripts/ | `setup_ssh_pubkey.sh` (server hardening, bukan domain framework), `install_metamask.sh` (project-specific) | Hapus `setup_ssh_pubkey.sh`. Replace `install_metamask.sh` dengan `install_wallet_extension.sh <backend>` |
| F9 | knowledge-base/games/ | folder `games/` dengan `game-template.md` | Rename → `domains/` dengan `target-template.md` |
| F10 | knowledge-base/strategies/ | counter-play hardcoded VIT/STR/AGI/INT + risk-assessment PvP-only | Generalised ke `counter-play.md` (RPS framework only), `risk-assessment.md` (reserve + streak), tambah `decision-framing.md`, `workflow-throughput.md`, `resource-management.md` |
| F11 | hermes-skills/phantom/phantom-pve | skill spesifik PvE | Hapus. Replace dengan `capy-workflow` (umum) |
| F12 | Skill catalog | `game-execution`/`testnet-discovery`/`strategy-engine`/`quest-completion`/`social-engagement` | Rename → `workflow-execution`/`target-research`/`decision-engine`/`task-completion`/`engagement` |
| F13 | Tools catalog | `wallet-manager` (MetaMask only), `social-bot` (Twitter w/ discord.gg/microfun) | Rename → `wallet-extension` (multi-backend), `communicator` (any platform, no project handle) |
| F14 | Methodology archetypes | konsep ada di `research/methodology.py` tapi tidak ada dokumentasi human-readable | Tambah `knowledge-base/archetypes/` dengan 12 dokumen detail (gameplay/points/governance/marketplace/infra/identity/transaction-volume/social/referral/collectible/mobile/competitive-grind) |
| F15 | LLM providers | 7 providers (Anthropic/OpenAI/OpenRouter/Groq/DeepSeek/Kimi/OpenCode) | Tambah Together AI + Google Gemini (OpenAI-compat), total 9 providers |
| F16 | Telegram commands | `/pve`/`/pvp`/`/quest` only | Canonical `/workflow`/`/decision`/`/tasks`/`/engagement` + legacy aliases |
| F17 | Chain abstraction | EVM-only assumed | `chain_family` enum `none|evm|solana|cosmos|bitcoin`, validation gates RPC/faucet loading only for chain-bound targets |
| F18 | Surface awareness | implicit web | Explicit `surface: web-app | mobile-app | mixed | on-chain` di target profile, validator skip selector checks untuk mobile |

### Yang tetap dipertahankan (v2.x → v3.0)

- Multi-provider LLM client + ModelRouter + budget tracker + fallback chain
- Resilience layer: structured errors, async_retry, multi-URL RPC failover, decimal-correct ERC20
- Encrypted v3 keystore (`wallet_security.py`) + stdin import mode
- SUPERAGENT integration: `SelfAudit` (4-layer), `build_debug_payload` (x3), `cycle_format` (3-block log)
- `research/methodology.py` (already generic, 12 archetypes baked in)
- Test suite shape, sebagian besar tests survive dengan minor naming updates

### Backwards compatibility

Setiap rename punya alias:
- `PhantomError`, `PhantomOrchestrator`, `PhantomScheduler` → tetap import-able
- `GrinderAgent`, `FighterAgent`, `QuesterAgent`, `SocializerAgent` → re-exported di `src.agents.__init__`
- `record_match()`, `get_matches_today()`, `get_recent_matches()`, `did_pve_today()`,
  `did_pvp_today()`, `get_consecutive_losses()`, `save_wallet_state()`,
  `get_latest_wallet_state()` → MemoryBackend menyimpan alias method
- `select_zone()`, `select_combat_class()`, `should_pvp()`, `evaluate_gear()`,
  `select_trait()` → StrategyEngine memberi alias
- `WalletManager.SELECTORS` (kelas atribut) → property compat
- `WalletSnapshot` (sekarang alias `ResourceSnapshot`)
- `wallet_state` (sebagai field di HealthReport) → property alias
- Capability flag aliases: `pve→workflow`, `pvp→decision`, `quests→tasks`, `social→engagement`
- Operation type aliases di memory: `match_type` column tetap diisi + dapat di-query
- Telegram commands lama (`/pve`, `/pvp`, `/quest`, `/social`) tetap dispatched ke handler yang benar
- Schema SQLite menambah kolom baru tanpa drop kolom lama (legacy `match_type`/`zone`/`opponent`/`xp_gained`/`micro_balance` semua tetap ada)

### Open items (out of scope for v3.0)

1. **Hardware wallet support** — untuk graduasi ke mainnet.
2. **Solana / Cosmos RPC tools** — `chain_family` enum sudah mendukung tapi tools layer masih EVM-only.
3. **Mobile harness** — `surface: mobile-app` saat ini hanya bypass validator; mobile-driven automation belum di-implement.
4. **Selector registry sentralisasi** — masih per-target di `config.yaml`.
5. **Browser launch consistency** — extension loading paksa headless=False (anti-detection trade-off).
6. **Telegram webhook mode** — saat ini long-poll 30s; webhook lebih hemat di server.
7. **Health-check HTTP endpoint** — untuk uptime monitoring eksternal.
8. **logrotate config** untuk `data/capy.log`.
9. **Concurrent multi-account farming** — arch saat ini single-browser, single-wallet.
10. **Datetime API modernisation** — `datetime.utcnow()` deprecated di Python 3.12+, sudah pakai `utc_now()` helper.

### How to verify

```bash
cd apps/capy-agents
pip install -r requirements.txt
python verify_install.py
python -m unittest discover tests -v
```

Smoke check yang dilakukan saat audit:

- Static grep: no occurrences of `pve|pvp|VIT|STR|AGI|INT|gear|stress|rugville|snipebot|ponzi|failed-launchpad|micro.fun` di luar (a) AUDIT/CHANGELOG ini, (b) backward-compat aliases dengan komentar legacy, (c) test fixtures yang sengaja mengetes alias compatibility.
- `python verify_install.py` → all modules load, tests run.
- Manual review: configs, skills, knowledge-base, tools/*/TOOL.md semua bebas project-specific identifiers.

---

## Historical (v2.0 → v2.7) — PHANTOM Testnet Grinder

> Catatan historis disimpan karena pola perubahannya berguna sebagai
> referensi untuk audit selanjutnya. CAPY mewarisi semua perbaikan di
> bawah, lalu dilanjut dengan globalisasi v3.0 di atas.

### v2.7 — broad-spectrum R&D methodology archetypes (2026-05-21)
- R&D methodology analysis sekarang mencakup governance, marketplace, infrastructure, identity/reputation, dan pola non-GameFi lainnya secara eksplisit.
- Executor blueprints membawa interaction traits sehingga execution layer bisa membedakan target stateful, snapshot-sensitive, async-proof, atau capital-locking.

### v2.6 — sharper R&D executor handoff (2026-05-21)
- Methodology synthesis menghasilkan executor blueprint, bukan hanya ranked hypotheses.
- Target families berbeda (gameplay / governance / marketplace / infrastructure / identity / DeFi / web-app / mobile-app / mixed) menghasilkan research tracks, validation steps, selector priorities, dan risk flags yang berbeda secara material.

### v2.5 — smarter R&D methodology analysis (2026-05-21)
- Modul `research/methodology.py` untuk signal extraction, hypothesis ranking, surface classification, dan executor blueprint generation.
- Discovery skill dan registry menekankan evidence collection, hypothesis ranking, validation planning, dan executor blueprint handoff.

### v2.4 — fail-fast target validation (2026-05-21)
- Active target config divalidasi SEBELUM browser launch, mencegah silent no-op pada profile kosong.
- Runtime network selection mengikuti active target profile dan dipropagasi ke RPC / faucet tools.
- Scheduler menerima merged per-target schedule overrides.

### v2.3 — capability-gated runtime (2026-05-21)
- Agent registration didorong oleh target capabilities — quest-only atau social-only campaigns tidak spawn agent yang tidak relevan.
- Workflow flow counts (`scenario_steps`, `step_limit`) jadi konfigurable, bukan hardcoded.
- Stat extraction membaca configured stat names, bukan asumsi domain-specific.

### v2.2 — generic-target refactor (2026-05-21)
- Removed runtime hard-coding ke single project di semua agents.
- Introduced `src/utils/targets.py` untuk membaca behavior dari `config/config.yaml`.
- Switched default repo state ke `generic-evm-template`.

### v2.1 — structural cleanup + capability layer (vs. v2.0)
- Removed ~30 dead/duplicate source files (`daemon.py`, dual `src/core/`, `src/browser/`, `src/wallet/`, `src/game/`, `src/social/`, `src/monitor/`, `src/notify/`, `automation/`).
- Added multi-provider LLM client (Anthropic native, OpenAI, OpenRouter, Groq, DeepSeek, Kimi, OpenCode Go).
- Added encrypted v3 keystore — `WALLET_PRIVATE_KEY` no longer required in `.env`.
- Added structured error types, async retry, multi-URL RPC failover, decimal-correct ERC20 balances.
- Added x1 SelfAudit + x3 debug payload + SUPERAGENT 3-block cycle log.
- Fixed system-prompt loader path bug.
- Test suite grew from ~35 → 71 tests.

### v2.0 — original PHANTOM Testnet Grinder
- Initial Hermes-style architecture: 5 agents + scheduler + memory + tools.
- Bound to single project (PvE/PvP/quests/social).
- Single-vendor LLM (OpenCode Go).
- Plaintext wallet in `.env`.

---

## Threat-model note (testnet-only by default)

`security.testnet_only: true` di shipped config. CAPY tidak menyertakan jalur
sign-and-send untuk mainnet. Saat user pindah ke mainnet:

1. Threat model harus di-revisit (HSM, gas limits, transaction simulation pre-sign).
2. Wallet backend harus pindah ke hardware (Ledger / Trezor / KMS).
3. Daily action caps + reserve thresholds harus dinaikkan signifikan.
4. `require_human_for: ["mainnet_action"]` harus tetap aktif.
