---
name: communicator
version: 1.1.0
type: notifier-and-engagement
language: python
dependencies: [playwright, httpx]
---

# Communicator Tool

## Overview

Two-faced tool:

1. **Notifier** — pushes structured alerts and daily reports to a
   runtime-configured channel. No channel is hardcoded; the operator picks
   one in `config/config.yaml.notifier`.
2. **Engagement adapter** — drives off-target reach actions (like, repost,
   share, follow, comment, join, link) on the channel the operator has
   chosen for engagement. Selectors come from `target_cfg.engagement` so
   adding a new platform = an entry in the profile, not a code change.

The combined surface replaces the v2 `social-bot` tool, which was hardcoded
to X/Twitter + a specific Discord invite.

## Supported Notifier Backends

| Backend     | `notifier.kind` | Status   | Notes |
|-------------|------------------|----------|-------|
| Telegram    | `telegram`       | default  | Bot token + chat id. |
| Discord     | `discord`        | stable   | Webhook URL. Operator owns the server; no hardcoded invite. |
| Slack       | `slack`          | stable   | Webhook URL. |
| Webhook     | `webhook`        | stable   | Generic HTTP POST `{severity, message, payload}`. |
| Stdout      | `stdout`         | dev      | Logs only, no I/O. Useful for local dev. |
| _custom_    | `custom:<name>`  | optional | Drop a class in `src/tools/notifier_backends/`. |

Switching is one config line:

```yaml
notifier:
  kind: webhook
  url: https://hooks.example.com/capy
  header: "CAPY"                # used as ALERT_HEADER prefix
```

## Supported Engagement Channels

The engagement side reads `target_cfg.engagement.primary_channel` and
`target_cfg.engagement.selectors`. CAPY ships sample selector blocks for X,
Farcaster, Lens, Telegram channel, Mastodon, and Reddit; operators add new
channels by writing a new selector block — no code change.

## Configuration

```yaml
notifier:
  kind: telegram                              # telegram | discord | slack | webhook | stdout | custom:*
  bot_token: ${TELEGRAM_BOT_TOKEN}
  chat_id: ${TELEGRAM_CHAT_ID}
  header: "CAPY"
  channels:                                    # optional logical → physical map
    alerts: ${TELEGRAM_CHAT_ID}
    daily_report: ${TELEGRAM_CHAT_ID}
    referral: ${TELEGRAM_CHAT_ID}

engagement:                                    # consumed by Engagement skill
  primary_channel: x
  handle: targetaccount
  base_url: "https://x.com/{handle}"
  selectors:
    like:           "[data-testid='like']"
    repost:         "[data-testid='retweet']"
    repost_confirm: "[data-testid='retweetConfirm']"
    follow:         "[data-testid='follow']"
    comment:        "[data-testid='reply']"
    post_button:    "[data-testid='tweetButton']"
  required_daily: [like, repost]
  obligations: [follow]
  rate:
    inter_action_seconds: 5
    daily_caps: {like: 1, repost: 1, share: 1, follow: 1, comment: 0}
```

## API

```python
from src.tools.notifier import Communicator, NOTIFIER_BACKENDS

NOTIFIER_BACKENDS    # -> {"telegram", "discord", "slack", "webhook", "stdout"} + custom

class Communicator:
    backend: str

    # Notifier side -----------------------------------------------------------
    async def alert(*, severity: str, message: str, payload: dict | None = None) -> bool
    async def broadcast(*, channel: str, payload: dict) -> bool
    async def daily_report(payload: dict) -> bool

    # Engagement side ---------------------------------------------------------
    async def like(target: str | None = None) -> bool
    async def repost(target: str | None = None) -> bool
    async def follow(target: str | None = None) -> bool
    async def comment(target: str | None = None, body: str = "") -> bool
    async def join(invite_url: str) -> bool
    async def link_account(provider: str) -> bool
    async def check_session_valid() -> bool
```

`severity` is one of `info | warning | critical`. The notifier prepends
`config.notifier.header` (default "CAPY") and a severity glyph; backends
render their own platform-native formatting (Markdown for Telegram/Discord,
Block Kit for Slack, raw JSON for webhook/stdout).

## Session Setup (Engagement)

1. Open the browser manually with `headless: false`.
2. Navigate to the engagement channel; log in normally.
3. Persist the session: `await context.storage_state(path="./data/sessions/<channel>.json")`.
4. Re-use the same `storage_state` for the agent — no fresh login.

The Engagement skill assumes a logged-in session. Headless login is **not**
attempted; bot-style logins get flagged and break the operator's reputation.

## Anti-Detection

- Uses the operator's real session, not a synthetic account.
- Only ever interacts with `target_cfg.engagement.handle` (and its declared
  targets).
- Hard daily caps from `rate.daily_caps`. Defaults are deliberately low.
- Inter-action delay from `rate.inter_action_seconds`.
- Reads/scrolls a few items before engaging (the skill's `_naturalize()`
  helper).

## Rate Limits (defaults)

| Action  | Max/Day | Reason                                              |
|---------|---------|-----------------------------------------------------|
| like    | 1       | Engagement-task minimum.                            |
| repost  | 1       | Engagement-task minimum.                            |
| share   | 1       | Engagement-task minimum.                            |
| follow  | 1       | One-shot obligation.                                |
| comment | 0       | Disabled by default; opt-in per target.             |
| page    | 5       | Browse + engage.                                    |

Operators can raise caps, but the agent will refuse to send any payload over
the cap.

## Error Handling

- Session expired → notifier alert `critical: "<channel> session expired"`
  + skill is skipped.
- Account suspended → all engagement disabled, notifier alert `critical`.
- Element not found → screenshot + skip; the daily sweep continues with
  remaining actions.
- Platform rate limit → exponential backoff, max 1h wait, then alert.

## Off-Limits

- No hardcoded invite URLs.
- No hardcoded channel handle, no specific community handles, no
  `discord.gg/microfun`.
- The communicator never reads outside `engagement.handle` / declared
  targets.
- No mass actions, no follow-back loops, no DM blasts.
