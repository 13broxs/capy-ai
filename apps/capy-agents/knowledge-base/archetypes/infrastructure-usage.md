---
archetype: infrastructure-usage
created: 2026-05-21
---

# Archetype: `infrastructure-usage`

## One-Sentence Definition

Reward is paid for **technical workloads** — deploying contracts, invoking
APIs, attesting proofs, running nodes, submitting inference jobs.

## Evidence Patterns

- A developer dashboard or API quota surface.
- "Submit N proofs", "deploy K contracts", "uptime ≥ X%".
- Off-chain proof submission with on-chain confirmation.
- Asynchronous reward settlement — credits may arrive minutes or hours
  after the workload completes.

## Reward Signal

`f(workload_count, breadth_of_apis, uptime, proof_volume)` →
`infra_reward`. Programmes vary: some pay per call, some pay per unique
endpoint touched, some pay flat for hitting an uptime SLA.

## Executor Blueprint

1. Map the **technical workload**: deploy, invoke, attest, prove.
2. Identify **off-chain submission** vs. **on-chain confirmation** — both
   may be required for credit.
3. Separate **one-time setup** (deploy a contract once) from **repeatable
   reward-bearing usage** (invoke that contract N times per day).
4. For uptime-based rewards, design **liveness probes** that don't drift
   below the SLA window.

## Risks

- **API quotas** — hitting the upstream provider's limit kills the cycle.
- **Hidden infrastructure costs** — RPC, storage, compute. Track them.
- **Async proof settlement** — proofs may settle hours later, masking
  failures behind apparent latency.
- **Single-point-of-failure** if the infra workload runs on one node.

## Cheapest Validation Checks

- Run **one end-to-end** infra task from setup to reward confirmation.
- Measure **latency** between job completion and credit assignment.
- Verify whether **usage breadth** (many endpoints) or **sustained uptime**
  matters more.

## Target Profile Hints

```yaml
chain_family: evm
pages:
  home: https://infra.example.com
activities:
  workflow:
    variants:
      api_call_loop:  { cost: 0.0001, difficulty: 1, reward_avg: 0.05, steps: 10 }
      proof_loop:     { cost: 0.01,   difficulty: 3, reward_avg: 0.5,  steps: 1  }
  tasks:
    priorities:
      - { match: ".*deploy.*",    priority: 1, reason: "One-shot enabler." }
      - { match: ".*uptime.*",    priority: 2, reason: "Continuous liveness probe." }
thresholds:
  rate_limit_safety_pct: 0.80                    # never burn >80% of API quota
```

## Related Archetypes

- Sometimes layered with `transaction-volume` (on-chain calls count both as
  infra usage and as raw tx volume) and `identity-reputation` (some infra
  programmes require KYB / dev verification).
