# CAPY — Multi-Agent Framework

> Domain-neutral, autonomous multi-agent framework for browser-driven and
> chain-aware targets. v3.0 — "Globalized": no project lock-in, no domain
> lock-in, no chain lock-in.

## What CAPY is

A Hermes-style multi-agent framework where every concrete project lives as a
**target profile**, not as code. The runtime walks the profile, registers
only the agents the profile actually needs, and produces structured cycle
reports that can be replayed and meta-reviewed.

A single CAPY install can drive:

- **Browser automation** — repeatable workflows on any web app
- **On-chain testnet operations** — EVM via Web3, with optional wallet
  popup automation (MetaMask, Rabby, Phantom-Solana, …)
- **Points / quest campaigns** — daily missions, claims, check-ins
- **DeFi volume campaigns** — swap / bridge / liquidity workflows
- **Governance participation** — proposals, votes, delegation cycles
- **Marketplace / NFT / collectible** — listing, bidding, milestone unlocks
- **Identity / reputation** — attestations, credential maintenance
- **Mobile-app campaigns** — task tracking only (browser does not apply)
- **Social engagement** — like / repost / share on any browseable platform

What changes between projects is the YAML profile, not the code.

## Architecture

```text
capy-agents/
├── main.py                     # Entry point (Orchestrator + Agents)
├── src/
│   ├── agents/                 # worker, strategist, curator, watcher, communicator
│   ├── orchestrator/           # CapyOrchestrator + APScheduler + Telegram
│   ├── llm/                    # 8-provider client + ModelRouter w/ budget
│   ├── memory/                 # async SQLite backend (operation/task/resource)
│   ├── strategy/               # decision engine, meta analyzer, self-audit
│   ├── research/               # methodology analyzer (12 archetypes)
│   ├── tools/                  # browser, wallet (pluggable), rpc, faucet, notifier
│   └── utils/                  # config, targets, retry, errors, debug, keystore
├── config/
│   ├── config.yaml             # target catalog + thresholds + limits
│   ├── agents.yaml             # role → model + fallback chain
│   ├── schedule.yaml           # cycle cadence (canonical names)
│   └── .env.example            # all provider env keys
├── agents/capy/                # AGENT.md / SOUL.md / MEMORY.md (system prompts)
├── skills/                     # human-readable skill specs
├── tools/                      # human-readable tool specs
├── hermes-skills/capy/         # OpenClaw / Hermes auto-load skills
├── knowledge-base/             # reusable patterns + 12 methodology archetypes
├── tests/                      # unit tests (run with verify_install.py)
└── data/                       # runtime artefacts (db, screenshots, profile)
```

## Capability matrix

| Capability | Agent registered | Default cadence | Notes |
|------------|------------------|-----------------|-------|
| `health`     | `WatcherAgent`     | every 30m         | Always on. RPC + resource + error rate. |
| `workflow`   | `WorkerAgent`      | every 4h          | Repeatable execution loop. |
| `decision`   | `StrategistAgent`  | 08:00 / 20:00 UTC | High-stakes single actions, gated by reserve + streak. |
| `tasks`      | `CuratorAgent`     | every 6h          | Sweep claimable tasks / quests / missions. |
| `engagement` | `CommunicatorAgent`| every 8h          | Like / repost / share on any browseable platform. |

The orchestrator registers an agent **only when its capability flag is
true** on the active target, so a quest-only campaign never spawns a
decision cycle, and a pure browser target never spawns RPC checks.

## Target model

`config/config.yaml` ships with an inert default. To run a real target,
duplicate one of the catalog templates, fill it in, then point
`agent.active_target` at the new id.

```yaml
agent:
  active_target: "my-project"

targets:
  defaults:
    enabled: false
    surface: "web-app"
    chain_family: "none"
    capabilities:
      health: true
      workflow: false
      decision: false
      tasks: false
      engagement: false
    selectors: {workflow: {}, decision: {}, tasks: {}, engagement: {}}
    activities: {workflow: {}, decision: {}, tasks: {}, engagement: {}}

  catalog:
    my-project:
      display_name: "My Project"
      enabled: true
      surface: "web-app"
      chain_family: "evm"
      network: "base-sepolia"
      capabilities:
        health: true
        workflow: true
        tasks: true
        engagement: true
      pages:
        home: "https://my-project.example/app"
        tasks: "https://my-project.example/quests"
      selectors:
        workflow:
          entry: '[data-testid="run-button"]'
          result_screen: ".result"
          result_text: ".reward-text"
        tasks:
          item: ".quest-item"
          claim: 'button:has-text("Claim")'
        engagement:
          post_article: 'article[data-testid="tweet"]'
          like_button: '[data-testid="like"]'
      engagement:
        platform: "x"
        handle: "myproject"
      resource:
        symbol: "POINTS"
        balance_keys: ["resource_balance"]
      activities:
        workflow:
          variants:
            daily-loop: { cost: 0, expected_reward: 50 }
            premium-loop: { cost: 10, expected_reward: 200 }
          preferred_variants: ["daily-loop"]
```

Validation runs **before** the browser launches, so a half-filled profile
fails loudly instead of running as a silent no-op.

## Runtime behavior

- Worker reads the active target's variant catalog and lets
  `StrategyEngine.select_workflow_variant()` pick the highest-EV one
  it can currently afford.
- Strategist gates itself on reserve, consecutive-failure streak, and
  daily action cap before committing.
- Curator iterates the configured task list, prioritises claimable items,
  records each as `task_progress(status="claimed")`.
- Communicator drives like / repost / share on the configured platform
  (X by default, but any platform with selectors works).
- Watcher persists resource snapshots (native + target resource +
  reserve %) and auto-claims faucets when the gas balance is critical.
- R&D follows the SUPPLIED-target methodology loop: collect signals →
  rank reward-model hypotheses across gameplay, quests, DeFi, governance,
  marketplace, infra, identity, mobile, and social flows → define
  cheapest validation checks → hand the Executor a target-specific
  blueprint.

## Quick start

```bash
cd apps/capy-agents
bash scripts/setup.sh
cp config/.env.example config/.env
# edit .env: fill in LLM provider keys, Telegram if you want operator commands

# (optional, only for chain-bound targets that need a browser wallet)
python setup_keystore.py
bash scripts/install_wallet_extension.sh metamask

python main.py
```

Before running automation against a real target, configure
`config/config.yaml` with:

1. target URLs
2. selector set
3. workflow variants (cost / expected_reward)
4. engagement platform + handle (if applicable)
5. capability flags

## Running tests

```bash
python -m unittest discover tests -v
python verify_install.py
```

## Notes

- Default profile is **intentionally inert** until you supply a real target.
- Testnet only out of the box (`security.testnet_only: true`).
- Mainnet flows must be layered onto this framework with HSM / hardware
  wallet support; CAPY itself does not include a mainnet sign path.
- Legacy class names (`GrinderAgent`, `FighterAgent`, `QuesterAgent`,
  `SocializerAgent`, `PhantomError`, `PhantomOrchestrator`,
  `PhantomScheduler`) are still importable as aliases so existing
  scripts don't break.
