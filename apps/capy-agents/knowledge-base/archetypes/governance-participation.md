---
archetype: governance-participation
created: 2026-05-21
---

# Archetype: `governance-participation`

## One-Sentence Definition

Reward is paid for participation in governance — **voting**, **proposal
submission**, **delegation**, and forum activity tied to the protocol's
decision-making surface.

## Evidence Patterns

- Snapshot.org space, Tally.xyz integration, or custom governance dApp.
- Proposals listed with a clear voting window and quorum target.
- Delegation surface with measurable voting power.
- Off-chain forum threads required as proof-of-engagement.
- Reward weight scales with **participation count** OR **voting weight**
  (or both, multiplicatively).

## Reward Signal

`f(votes_cast, proposals_authored, delegations_received, forum_posts)` →
`governance_reward`. The exact formula is usually published.

## Executor Blueprint

1. Map the proposal / voting lifecycle: draft → forum discussion →
   snapshot block → vote → tally → execute.
2. Determine the reward driver: **voting power**, **count of votes**,
   **forum activity**, or **delegation received**. Each requires a
   different optimal strategy.
3. Sequence: build voting power (delegation or holdings) → cast every
   eligible vote → maintain forum presence proportional to reward weight.
4. Track snapshot timing — voting *after* the snapshot block earns nothing.

## Risks

- **Snapshot cutoff mistakes** — a vote cast 30 seconds after snapshot
  block is wasted gas + signature.
- **Forum / wallet identity mismatch** — some programmes require linking
  forum handle to voting address; mismatched proofs invalidate the entry.
- **Voting "wrong"** rarely loses reward outright but can burn reputation
  in social-graph governance.

## Cheapest Validation Checks

- Verify eligibility requirements (token holdings, delegation, badge).
- Check whether off-chain forum tasks are required before voting counts.
- Measure reward dependency on **participation count** vs. **voting
  weight**.

## Target Profile Hints

```yaml
chain_family: evm
pages:
  home: https://gov.example.com
  tasks: https://gov.example.com/proposals
activities:
  decision:
    stat_names: [yes, no, abstain]
    counters: {yes: no, no: yes, abstain: yes}
  tasks:
    priorities:
      - { match: ".*proposal.*open.*",   priority: 1, reason: "Vote before snapshot." }
      - { match: ".*forum.*",            priority: 3, reason: "Maintenance posts." }
thresholds:
  consecutive_failure_limit: 1                  # don't repeatedly miss snapshot blocks
```

## Related Archetypes

- Often co-occurs with `identity-reputation` (forum identity is a credential)
  and `points-farming` (votes earn points).
