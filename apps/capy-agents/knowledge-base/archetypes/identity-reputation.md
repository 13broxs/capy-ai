---
archetype: identity-reputation
created: 2026-05-21
---

# Archetype: `identity-reputation`

## One-Sentence Definition

Reward (or **eligibility to claim other rewards**) depends on **verified
identity, credentials, attestations, and a maintained reputation score**.

## Evidence Patterns

- Soul-bound credential, Passport, "score", or attestation surface.
- "Reach reputation X to claim", "verify Y proofs before this season ends".
- One-shot KYC / KYB gates that unlock everything downstream.
- Periodic reputation maintenance — score decays without continued activity.

## Reward Signal

`identity_score >= threshold` → eligibility flag, rather than a per-action
payment. Identity is usually a **multiplier or gate**, not the direct
reward.

## Executor Blueprint

1. List **mandatory attestations** and proof documents required to unlock
   downstream tasks.
2. Determine **which identity proofs** unlock the highest-value downstream
   tasks; sequence those first.
3. Separate **one-time setup** (KYC, link wallet to forum) from
   **repeatable maintenance actions** (re-verify quarterly, refresh
   passport score).
4. Bind identity to a single wallet — splitting identity across wallets is
   how operators accidentally fail sybil checks.

## Risks

- **Irreversible identity binding** — once your wallet is linked to a
  passport, switching wallets forfeits the score.
- **Manual review / KYC gates** that take days to clear; plan around them.
- **Score decay** — some scores require periodic activity to maintain.
- **Cross-platform identity drift** — a Discord handle mismatched to a
  Farcaster handle can invalidate proofs.

## Cheapest Validation Checks

- List the **mandatory attestations** and proof documents.
- Verify whether the identity score **decays or compounds** over time.
- Check which **downstream tasks** require verified reputation status —
  these are the targets to plan around.

## Target Profile Hints

```yaml
pages:
  home:    https://id.example.com
  tasks:   https://id.example.com/credentials
activities:
  tasks:
    priorities:
      - { match: ".*attest.*",         priority: 1, reason: "Gates everything else." }
      - { match: ".*verify.*identity.*",priority: 1, reason: "Gates everything else." }
      - { match: ".*refresh.*passport.*",priority: 4,reason: "Maintenance." }
  engagement:                                  # link-account flows
    obligations: [link, verify]
```

## Related Archetypes

- Often a prerequisite for `governance-participation`, `infrastructure-usage`,
  or any other archetype with sybil resistance.
