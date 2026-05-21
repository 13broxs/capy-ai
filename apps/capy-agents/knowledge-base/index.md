---
title: CAPY Knowledge Base Index
created: 2026-05-18
updated: 2026-05-21
---

# Knowledge Base Index

The knowledge base is **domain-neutral by design**. Anything specific to a
target (gear stats, zone tables, PvE/PvP mechanics, governance proposal IDs,
DEX pair addresses) belongs in a `domains/<target-id>` profile, never here.

## Core Reusable Material

- [networks/base-sepolia](networks/base-sepolia.md) — example EVM network
  profile (RPCs, faucets, explorers, gas references).
- [patterns/wallet-connect](patterns/wallet-connect.md) — connect-modal +
  popup-approval pattern, wallet-backend agnostic.
- [patterns/transaction-flow](patterns/transaction-flow.md) — approval →
  confirmation → verification pattern.
- [patterns/ui-interaction](patterns/ui-interaction.md) — selector strategy,
  retry semantics, screenshot audit trail.
- [patterns/anti-detection](patterns/anti-detection.md) — human-like
  interaction guidance.
- [strategies/resource-management](strategies/resource-management.md) — gas
  budget, native reserve, cooldown planning (renamed from
  `energy-optimization` so it generalises beyond game-loop "energy").
- [strategies/risk-assessment](strategies/risk-assessment.md) — bankroll
  protection, reserve floor, failure-streak handling.
- [strategies/decision-framing](strategies/decision-framing.md) — generic
  counter-pick / option-scoring thinking (renamed from `counter-play`).
- [strategies/workflow-throughput](strategies/workflow-throughput.md) —
  action prioritisation, cost-per-reward weighting (renamed from
  `reward-maximization`).

## Archetypes

Twelve methodology archetypes the `ResearcherAgent` ranks against. Each is a
short doc that defines the archetype's reward model, evidence patterns, and
suggested executor blueprint. See [archetypes/](archetypes/index.md).

## Domain Templates

- [domains/_template/target-template](domains/_template/target-template.md)
  — base template for declaring a new operator-supplied target. Copy +
  rename to `domains/<your-target-id>/profile.md` and fill in.

## Off-Limits

- No PHANTOM, no Testnet Grinder, no micro.fun, no zone tables, no
  PvE/PvP/VIT-STR-AGI-INT, no Discord invite URLs.
- All examples must be expressible in any of the 12 archetypes; if an
  example only makes sense for one vertical, it lives in `domains/`.
