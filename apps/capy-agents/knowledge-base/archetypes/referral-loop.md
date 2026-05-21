---
archetype: referral-loop
created: 2026-05-21
---

# Archetype: `referral-loop`

## One-Sentence Definition

Reward depends on **inviting new participants** into the target — referral
codes, invite trees, "share to earn" mechanics, multi-tier downstream
attribution.

## Evidence Patterns

- Unique referral code or link per user.
- Per-referral payout, sometimes scaled by downstream activity.
- Referral leaderboards or tier badges.
- "Top inviters get bonus", "K referrals to unlock next tier".

## Reward Signal

`f(direct_referrals, downstream_activity, depth_tiers)` →
`referral_reward`. Some programmes pay flat per referral; others scale by
referred users' on-chain volume.

## Executor Blueprint

1. Model invite depth, unlock thresholds, and reward asymmetry between
   direct and downstream referrals.
2. Determine whether **executor effort** should optimise **invitations**
   (broadcasting the code) or **core usage** (so the operator's referrals
   stay productive and pay multi-tier rewards).
3. Map distribution channels — the communicator's `_do_referral` handler
   broadcasts the code to operator-configured channels.
4. Track per-referral conversion → drop low-converting channels.

## Risks

- **High sybil sensitivity** — referrals between the operator's own
  wallets get caught and forfeit rewards.
- **Manual verification gates** — some programmes hold rewards until a
  human reviews the referral tree.
- **Decay rules** — referrals from inactive users may stop paying out.
- **Reputation cost** — over-broadcasting the code on community channels
  burns goodwill.

## Cheapest Validation Checks

- Find the **referral payout thresholds** (1st, 5th, 25th, etc.).
- Verify whether referral rewards depend on **downstream activity** (more
  work for the agent) or just **registration** (one-shot).

## Target Profile Hints

```yaml
engagement:
  primary_channel: x
  obligations: [link]
  referral_link: https://target.example.com/?ref=YOURCODE
  referral_copy: "Joining target.example.com via this link earns us both bonus."
  referral_channel: target_alpha           # internal logical channel; resolved by notifier.channels
```

## Related Archetypes

- Often layered on top of `points-farming` (referrals multiply points) and
  `social-verification` (the referral lives on a social channel).
