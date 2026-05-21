---
name: capy-orchestrator
description: "Start, stop, and manage the CAPY autonomous multi-agent daemon."
tags: [capy, multi-agent, orchestrator, daemon, generic-target]
platforms: [linux]
---
# CAPY Orchestrator

Manage the CAPY autonomous multi-agent runtime.

## When to Use

- User says "start capy", "stop capy", "capy status".
- User asks about configuring a new target profile (gaming, points campaign,
  governance, DEX volume, NFT marketplace, infra, mobile, etc.).
- User wants to check CAPY health, wallet reserve, schedule, or daily report.
- User says "capy report", "daily report".

## Project Location

`/home/capy/capy-agents` (operator may override; the systemd unit ships with
that path as `WorkingDirectory`).

## Architecture

CAPY is a Hermes-style multi-agent system with **5 worker agents** plus
orchestrator + telegram-interface. Names are domain-neutral so the same
runtime fits any target vertical.

- **WorkerAgent**       — executes the target's primary workflow loop.
- **StrategistAgent**   — runs the high-stakes decision cycle.
- **CuratorAgent**      — sweeps and completes task line items.
- **CommunicatorAgent** — drives off-target engagement (likes / reposts /
  follows / verifies / referrals) through the configured channel.
- **WatcherAgent**      — health + reserve + anomaly monitoring.
- **ResearcherAgent**   — methodology / archetype analysis for new targets.
- **CapyOrchestrator**  — coordinates all agents via APScheduler.
- **TelegramInterface** — operator commands (see below). Other notifier
  backends share the same command surface.

Legacy aliases (`GrinderAgent / FighterAgent / QuesterAgent /
SocializerAgent / PhantomOrchestrator`) survive in `src/agents/__init__.py`
for backward compatibility but should not be used in new code.

## Starting CAPY

### Via systemd (recommended)

```bash
sudo systemctl start capy
sudo systemctl enable capy
```

### Manual (for debugging)

```bash
cd /home/capy/capy-agents
source .venv/bin/activate
export DISPLAY=:99
Xvfb :99 -screen 0 1920x1080x24 &
python main.py
```

## Stopping

```bash
sudo systemctl stop capy
```

## Status Check

```bash
sudo systemctl status capy
journalctl -u capy --no-pager -n 50
```

## Running Tests

```bash
cd /home/capy/capy-agents
source .venv/bin/activate
python -m unittest discover tests -v
```

## Configuration

- `config/config.yaml`    — agent identity, thresholds, networks, target
  templates.
- `config/agents.yaml`    — LLM model assignments + provider routing.
- `config/schedule.yaml`  — cycle cadence
  (`workflow / decision / tasks / engagement / health / report / meta_review`).
- `config/.env`           — wallet keystore password, notifier tokens
  (secrets; never commit).

## Notifier Commands (canonical)

- `/status`     — system status + LLM budget.
- `/workflow`   — force a workflow cycle.
- `/decision`   — force a decision cycle.
- `/tasks`      — force a task sweep.
- `/engagement` — force an engagement sweep.
- `/report`     — emit the daily report.
- `/pause`      — pause the scheduler.
- `/resume`     — resume the scheduler.
- `/help`       — list commands.

Legacy aliases (`/pve /pvp /quest /social`) still work and are silently
mapped to the canonical commands above.

## VNC Debug

```bash
x11vnc -display :99 -rfbport 5900 -passwd capy &
# Connect VNC to <host>:5900
```

## Wallet Setup

```bash
cd /home/capy/capy-agents
source .venv/bin/activate
python setup_keystore.py                              # interactive: generate new keystore
python setup_keystore.py --stdin                      # import from stdin (key never in history)
python setup_keystore.py --import-key 0xPRIVATE_KEY   # discouraged; use --stdin instead
```

The previous `setup_wallet.py` was renamed to `setup_keystore.py` and now
writes a v3 JSON keystore (AES-256-GCM, Argon2id KDF) into
`data/keystores/active.json`.

## Off-Limits

- No reference to PHANTOM, testnet-grinder, PvE, PvP, gear, zones, or
  micro.fun — all of those were removed in v3.0.
- The orchestrator is **target-agnostic**; vertical-specific behaviour lives
  in `target_cfg`, never in this skill.
