# capy-ai

Top-level repository for the **CAPY Multi-Agent Framework** (formerly
`phantom-testnet-grinder`).

## Layout

```
.
├── apps/
│   └── capy-agents/                # the runtime — see apps/capy-agents/README.md
├── docs/
│   ├── audits/
│   │   └── capy-agents.md          # latest audit summary
│   └── superagent/                 # historical Hermes/SuperAgent references
└── capy-ai-globalized.zip          # snapshot of apps/capy-agents at v3.0.0
```

## What's inside `apps/capy-agents`

Domain-neutral multi-agent runtime. The same orchestrator drives any
operator-supplied target profile — browser-driven game, points campaign,
governance, DEX volume, NFT marketplace, infra workload, identity
programme, mobile app, etc.

Five canonical agents:

- `WorkerAgent`       — workflow loop.
- `StrategistAgent`   — high-stakes decision cycle.
- `CuratorAgent`      — task sweep.
- `CommunicatorAgent` — off-target engagement (notifier + reach actions).
- `WatcherAgent`      — health + reserve + anomaly monitoring.

Plus `ResearcherAgent` (methodology analysis), `CapyOrchestrator`, and
`TelegramInterface`. Legacy v2.x names survive as aliases.

## Quick Start

```bash
cd apps/capy-agents
cp config/.env.example config/.env       # fill in tokens
python -m venv .venv && source .venv/bin/activate
pip install -r requirements.txt
python verify_install.py
python -m unittest discover tests -v     # 107 tests, all green
```

See `apps/capy-agents/README.md` for the full operator manual.

## Audit & Changelog

- `apps/capy-agents/AUDIT.md`     — v2.x → v3.0 audit (findings + diffs).
- `apps/capy-agents/CHANGELOG.md` — implementation changelog.
- `docs/audits/capy-agents.md`    — top-level audit summary.
