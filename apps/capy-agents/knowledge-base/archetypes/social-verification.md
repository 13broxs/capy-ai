---
archetype: social-verification
created: 2026-05-21
---

# Archetype: `social-verification`

## One-Sentence Definition

Reward is paid for **mostly off-chain reach actions** on social channels —
account linking, follows, likes, reposts, comments, channel joins.

## Evidence Patterns

- "Follow @X to qualify", "join Discord server Y", "link Twitter to claim".
- A small list of mandatory channels: usually X/Twitter, Discord/Telegram,
  Farcaster, Lens, sometimes Reddit / Telegram channels.
- Tasks split into **one-time** (link, follow, join) and **repeatable**
  (daily like / repost).
- Anti-bot scrutiny is high — repeated identical engagement gets flagged.

## Reward Signal

`f(linked_accounts, daily_actions, channel_membership)` → `reach_reward`.
Usually a small absolute contribution but a **gate** for other archetypes.

## Executor Blueprint

1. Map **one-time** vs. **repeatable** social actions per channel.
2. Identify official channels + proof requirements (some programmes
   require the action to be visible on a public timeline, others require
   the user to submit the URL).
3. For repeatable actions, set **low daily caps** in `engagement.rate.
   daily_caps` and accept the rate; over-engaging is a worse failure mode
   than under-engaging.
4. Use an **existing logged-in session** — `tools/communicator/TOOL.md`
   describes the session bootstrap.

## Risks

- **Platform rate limits** — exceeding X's like quota lands the account in
  a soft-shadow for hours.
- **OAuth / linking fragility** — connect flows break when the platform
  ships a new auth surface.
- **Identity drift** — handle changes invalidate prior proofs.
- **Bot detection** — automation patterns are visible if you don't
  naturalise pacing.

## Cheapest Validation Checks

- Confirm **which social links are mandatory** (vs. optional bonus).
- Test whether actions must be completed **in-app** (inside the campaign
  surface) or **externally** (on the platform itself).
- Verify whether a follow / like must persist (some campaigns audit later
  and disqualify unfollows).

## Target Profile Hints

```yaml
capabilities:
  engagement: true
engagement:
  primary_channel: x
  handle: targetaccount
  required_daily: [like, repost]
  obligations:    [follow, link]
  rate:
    inter_action_seconds: 8
    daily_caps:
      like: 1
      repost: 1
      follow: 1
      comment: 0
```

## Related Archetypes

- Often layered on top of `points-farming` (social actions earn points)
  and `referral-loop` (sharing the link is itself a social action).
