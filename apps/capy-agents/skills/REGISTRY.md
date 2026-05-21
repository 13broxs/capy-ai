---
title: CAPY Skill Registry
version: 3.0.0
agent: capy
created: 2026-05-18
updated: 2026-05-21
---

# Skill Registry

The Skill Registry tells the orchestrator **which capability flag fires which
skill**. Skills are domain-neutral: they consume a `target_cfg` profile and
operate on whatever vertical the operator has activated (gaming, points,
governance, DEX, NFT marketplace, infra, identity, social, referral,
collectible, mobile, etc.).

## Routing Table

| Trigger / Intent | Skill | Priority | Autonomy |
|---|---|---|---|
| `capability.health == true` / timer 30m | `progress-monitor` | 0 | auto |
| `capability.workflow == true` / cooldown elapsed | `workflow-execution` | 1 | auto |
| `capability.tasks == true` / timer 6h | `task-completion` | 2 | auto |
| `capability.decision == true` / window matched | `decision-engine` | 3 | log |
| `capability.engagement == true` / timer 3h | `engagement` | 4 | log |
| "navigate to page" / "click selector" | `browser-automation` | — | auto |
| "connect wallet" / "sign payload" | `wallet-operations` | — | auto |
| "research target" / "build executor blueprint" | `target-research` | 5 | confirm |

> Legacy capability flags (`pve`, `pvp`, `quests`, `social`) are still accepted
> as input and silently routed to (`workflow`, `decision`, `tasks`,
> `engagement`) — see `src/utils/targets.py` `CAPABILITY_ALIASES`.

## Skill Dependencies

```text
workflow-execution
  ├── browser-automation
  ├── wallet-operations
  └── decision-engine          (optional — when workflow has variant tradeoffs)

task-completion
  ├── browser-automation
  ├── wallet-operations
  └── engagement               (optional — when tasks require off-target proof)

engagement
  ├── browser-automation
  └── (off-target adapter, e.g. tools/communicator)

decision-engine
  └── (pure logic; reads memory + target profile, no I/O)

progress-monitor
  ├── browser-automation
  └── wallet-operations

target-research
  ├── browser-automation
  ├── engagement
  └── src/research/methodology (signal extraction + archetype ranking + blueprint)
```

## Research Loop (R&D)

```text
TRIGGER
  → collect raw observations from target surface
  → extract signals
  → cluster methodology hypotheses
  → rank likely reward model (archetype)
  → define cheapest validation checks
  → build executor blueprint
  → hand WorkerAgent a methodology-specific blueprint
```

## Supported Methodology Archetypes

`research.methodology` ranks signals against 12 archetypes documented under
`knowledge-base/archetypes/`. Canonical labels (verbatim from
`src/research/methodology.py`):

- `competitive-grind` — leaderboards, seasons, placement rewards.
- `points-farming` — repeatable quests, missions, XP, check-ins.
- `gameplay-progression` — action loops, charges, inventory, scene state.
- `transaction-volume` — swaps, bridges, liquidity, contract breadth.
- `governance-participation` — proposals, delegation, voting, snapshots.
- `marketplace-activity` — listings, bids, fills, settlement loops.
- `infrastructure-usage` — deploy, node, API, proofs, async settlement.
- `identity-reputation` — profiles, attestations, reputation gates.
- `social-verification` — follows, posts, account linking.
- `referral-loop` — invite trees, code sharing, growth incentives.
- `collectible-progression` — badges, NFTs, unlockable tiers.
- `mobile-app-ops` — mobile install / login / push / device-binding flows.

## Skill Versioning

| Skill | Version | Last Updated |
|-------|---------|--------------|
| `browser-automation` | 1.1.0 | 2026-05-21 |
| `wallet-operations` | 1.1.0 | 2026-05-21 |
| `workflow-execution` | 1.0.0 | 2026-05-21 |
| `task-completion` | 1.0.0 | 2026-05-21 |
| `decision-engine` | 1.0.0 | 2026-05-21 |
| `engagement` | 1.0.0 | 2026-05-21 |
| `progress-monitor` | 1.0.0 | 2026-05-21 |
| `target-research` | 2.1.0 | 2026-05-21 |
