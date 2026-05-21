---
title: Methodology Archetypes Index
created: 2026-05-21
updated: 2026-05-21
---

# Methodology Archetypes

`ResearcherAgent` ranks every observation against twelve archetypes. Each
archetype defines:

- the **reward signal** the target is most likely paying for,
- the **evidence patterns** that indicate this archetype,
- the **executor blueprint** the WorkerAgent should follow once the archetype
  is selected,
- the **risks** to budget for,
- and the **cheapest validation checks** to confirm the hypothesis.

The runtime label set lives in `src/research/methodology.py`. The names below
match that set verbatim — change the label in code and here together.

## The Twelve

| Label                       | Reward signal in one sentence |
|-----------------------------|-------------------------------|
| [competitive-grind](competitive-grind.md)         | Highest score on a leaderboard before snapshot. |
| [points-farming](points-farming.md)               | Cumulative points across many cheap actions.    |
| [gameplay-progression](gameplay-progression.md)   | Loop-based action units with stateful UI.        |
| [transaction-volume](transaction-volume.md)       | Repeated on-chain interactions.                  |
| [governance-participation](governance-participation.md) | Votes / proposals / delegations.            |
| [marketplace-activity](marketplace-activity.md)   | Listings, bids, fills on a marketplace.          |
| [infrastructure-usage](infrastructure-usage.md)   | Deploy / invoke / attest / prove.                |
| [identity-reputation](identity-reputation.md)     | Verified credentials, attestations, profile bumps.|
| [social-verification](social-verification.md)     | Account-linking + simple reach actions.          |
| [referral-loop](referral-loop.md)                 | Invite trees and growth incentives.              |
| [collectible-progression](collectible-progression.md) | Badge / NFT / milestone unlock paths.       |
| [mobile-app-ops](mobile-app-ops.md)               | Mobile-app install / login / push flows.         |

## How a Target Maps to Archetypes

A real target is rarely a single archetype; usually one is dominant with one
or two supporting. The `ResearcherAgent.synthesize` method returns the
ranked list. Operators copy the top archetype's blueprint into their
`target_cfg.activities.*` and refine from there.

## Cross-References

- Runtime: `src/research/methodology.py`.
- Skill:   `skills/target-research/SKILL.md`.
- Tests:   `tests/test_methodology.py`.
