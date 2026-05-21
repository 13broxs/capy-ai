---
title: "[TARGET NAME] — Overview"
id: "[target-id]"
network: "[network-name or 'none']"
url: "[primary-url]"
docs: "[docs-url]"
status: "testnet-live / mainnet / upcoming / beta"
archetype_primary: "[competitive-grind | points-farming | gameplay-progression | transaction-volume | governance-participation | marketplace-activity | infrastructure-usage | identity-reputation | social-verification | referral-loop | collectible-progression | mobile-app-ops]"
archetype_secondary: ["[optional second archetype]"]
created: YYYY-MM-DD
---

# [TARGET NAME]

> This is a **profile template**. Copy to `domains/<target-id>/profile.md`
> and fill in. Anything specific to your vertical lives in this file — the
> CAPY core stays domain-neutral.

## What Is It

[Brief description of the protocol / dApp / mobile app / campaign.]

## Current Status

- **Phase**: testnet / mainnet / beta / preview / closed-alpha.
- **Network / surface**: `[chain + chain-id]` or `web-only` or `mobile-app`.
- **Rewards**: [points / NFT / WL / native token / tier badge / reputation].
- **Duration**: [campaign window, snapshot block, end date].

## Reward Mechanics

[How does the target reward participation? Which archetype dominates? Link
to the archetype doc under `knowledge-base/archetypes/`.]

## Economy

[Token system, costs, rewards, earning mechanics. Capital lockup rules.]

## Key Actions for the Agent

### Daily / Per Cycle

- [Actions the agent runs every workflow cycle.]
- [Cooldowns, regen rates, daily caps.]

### Periodic

- [Weekly, monthly, epoch-bound actions.]

### One-Time

- [Setup actions: link account, KYC, deploy contract, mint identity badge.]

## URLs

- Main:      `[url]`
- Docs:      `[url]`
- Explorer:  `[url]`
- Faucet:    `[url]`
- Channel:   `[off-target engagement channel]`
- Identity:  `[handle / wallet / proof URL]`

## UI Flow (to map)

[Document page structure, key buttons, navigation, deep links.]

## Selector Map (initial draft)

```yaml
selectors:
  workflow:
    entry:   "[CSS / data-testid]"
    collect: "[CSS / data-testid]"
  decision:
    entry:         "[CSS]"
    queue:         "[CSS]"
    result_screen: "[CSS]"
  tasks:
    item:   "[CSS]"
    status: "[CSS]"
    claim:  "[CSS]"
  rank:
    row: "[CSS]"
```

## Activities

```yaml
capabilities:
  health:     true
  workflow:   true|false
  decision:   true|false
  tasks:      true|false
  engagement: true|false

activities:
  workflow:
    variants:
      cheap:    { cost: 0, difficulty: 1, reward_avg: 0, steps: 1 }
      balanced: { cost: 0, difficulty: 0, reward_avg: 0, steps: 0 }
      best:     { cost: 0, difficulty: 0, reward_avg: 0, steps: 0 }
  decision:
    stat_names: []
    counters:   {}
  drop:
    slots: []
    rarity_floor_store: 3
    rarity_floor_sell: 4
  tasks:
    priorities: []                            # overrides default rules

engagement:
  primary_channel: x
  handle:          ""
  required_daily:  []
  obligations:     []
  rate:
    inter_action_seconds: 5
    daily_caps:
      like: 1
      repost: 1
      follow: 1
      comment: 0
```

## Rewards Structure

[What does the operator get out of this? Points, NFT, allocation, badge,
reputation score, dollar value at snapshot.]

## Risk Assessment

- **Time investment**:    low / medium / high
- **Reward potential**:   low / medium / high
- **Complexity**:         low / medium / high
- **Competition**:        low / medium / high
- **Sybil risk**:         low / medium / high
- **Verdict**:            PURSUE / SKIP / MONITOR

## Cross-References

- Archetype: `knowledge-base/archetypes/<archetype>.md`
- Strategies: `knowledge-base/strategies/*`
- Patterns: `knowledge-base/patterns/*`
