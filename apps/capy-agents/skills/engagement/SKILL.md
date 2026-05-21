---
name: engagement
version: 1.0.0
agent: capy
triggers: [engagement_task, daily_engagement, link_account]
tools: [communicator, browser-automation]
autonomy: log
---

# Engagement Skill

## Purpose

Off-target obligations: account-linking proofs, reach actions (like / repost /
share / follow / comment), invite-loop participation, and verification flows.

The skill operates on *whatever* off-target channel the operator configures —
X/Twitter, Farcaster, Lens, Mastodon, Telegram channel, Reddit thread, custom
web forum, mobile in-app push, etc. There is **no hard-coded channel, no
hard-coded URL, no hard-coded selector**.

## Capabilities

- `run_action(kind, target=None)` — execute one engagement action: `like`,
  `repost`, `share`, `follow`, `comment`, `join`, `link`, `verify`,
  `referral`, `generic`.
- `link_account(provider)` — drive a single OAuth / SSO link flow.
- `complete_daily()` — fire every action required by the active target.
- `summary()` — return `{kind: bool}` for the last sweep.

## Configuration

```yaml
engagement:
  primary_channel: x                           # x | farcaster | lens | telegram | reddit | custom
  handle: targetaccount                        # the off-target account/page to engage
  base_url: https://x.com/{handle}             # selector template; {handle} is interpolated
  selectors:
    like:           "[data-testid='like']"
    like_active:    "[data-testid='unlike']"
    repost:         "[data-testid='retweet']"
    repost_confirm: "[data-testid='retweetConfirm']"
    follow:         "[data-testid='follow']"
    comment:        "[data-testid='reply']"
    post_button:    "[data-testid='tweetButton']"
  required_daily:                              # what must fire per UTC day
    - like
    - repost
  obligations:                                 # one-shots that should be completed once
    - link
    - follow
    - join
  rate:
    inter_action_seconds: 5                     # delay between actions
    daily_caps:
      like: 1
      repost: 1
      share: 1
      comment: 0
      follow: 1
```

All keys are optional. If the active target doesn't need engagement, set
`capabilities.engagement: false` and the agent skips this skill entirely.

## Reference Implementation

```python
class Engagement:
    """Driver for off-target obligations. Channel-agnostic — selectors come
    from target_cfg['engagement']."""

    def __init__(self, browser, target_cfg, memory, communicator=None):
        self.browser = browser
        self.target_cfg = target_cfg
        self.memory = memory
        self.communicator = communicator       # optional notifier/messaging backend

    async def run_action(self, kind: str, target: str | None = None) -> bool:
        engagement = self.target_cfg.get("engagement", {})
        if not engagement:
            return False

        if await self._daily_cap_hit(kind, engagement):
            return False

        try:
            ok = await getattr(self, f"_do_{kind}")(target, engagement)
        except AttributeError:
            ok = await self._do_generic(kind, target, engagement)
        except Exception as exc:
            await self.memory.log_error("engagement", kind=kind, error=str(exc))
            ok = False

        await self.memory.record_engagement(kind=kind, target=target, ok=ok)
        await asyncio.sleep(engagement.get("rate", {}).get("inter_action_seconds", 5))
        return ok

    async def complete_daily(self) -> dict:
        engagement = self.target_cfg.get("engagement", {})
        results: dict[str, bool] = {}
        for kind in engagement.get("required_daily", []):
            results[kind] = await self.run_action(kind)
        for obligation in engagement.get("obligations", []):
            if not await self.memory.is_obligation_completed(obligation):
                results[obligation] = await self.run_action(obligation)
        return results

    # ----- action handlers --------------------------------------------------

    async def _do_like(self, target, engagement):
        url = self._resolve_url(target, engagement)
        if url: await self.browser.navigate(url)
        sel = engagement["selectors"].get("like")
        if not sel: return False
        await self.browser.safe_click(sel)
        return True

    async def _do_repost(self, target, engagement):
        url = self._resolve_url(target, engagement)
        if url: await self.browser.navigate(url)
        sel = engagement["selectors"].get("repost")
        if not sel: return False
        await self.browser.safe_click(sel)
        confirm = engagement["selectors"].get("repost_confirm")
        if confirm:
            await self.browser.page.wait_for_timeout(800)
            await self.browser.safe_click(confirm)
        return True

    async def _do_follow(self, target, engagement):
        url = self._resolve_url(target, engagement)
        if url: await self.browser.navigate(url)
        sel = engagement["selectors"].get("follow")
        if not sel: return False
        await self.browser.safe_click(sel)
        return True

    async def _do_comment(self, target, engagement):
        url = self._resolve_url(target, engagement)
        if url: await self.browser.navigate(url)
        sel = engagement["selectors"].get("comment")
        post_sel = engagement["selectors"].get("post_button")
        if not (sel and post_sel): return False
        await self.browser.safe_click(sel)
        # Body comes from the target profile or memory. Never hardcoded.
        text = engagement.get("default_comment", "")
        await self.browser.page.keyboard.type(text)
        await self.browser.safe_click(post_sel)
        return True

    async def _do_share(self, target, engagement):
        return await self._do_repost(target, engagement)

    async def _do_join(self, target, engagement):
        url = target or engagement.get("join_url")
        if not url: return False
        await self.browser.navigate(url)
        sel = engagement["selectors"].get("join")
        if sel:
            await self.browser.safe_click(sel)
        return True

    async def _do_link(self, target, engagement):
        provider = target or engagement.get("link_provider", "default")
        return await self.link_account(provider)

    async def _do_verify(self, target, engagement):
        # Verification flows are heterogeneous. The driver only orchestrates
        # navigation; the operator's profile supplies selectors.
        url = self._resolve_url(target, engagement, "verify_url")
        if url: await self.browser.navigate(url)
        sel = engagement["selectors"].get("verify")
        if sel:
            await self.browser.safe_click(sel)
        return True

    async def _do_referral(self, target, engagement):
        if self.communicator:
            link = engagement.get("referral_link") or ""
            return await self.communicator.broadcast(
                channel=engagement.get("referral_channel", "default"),
                payload={"text": engagement.get("referral_copy", ""), "link": link},
            )
        return False

    async def _do_generic(self, kind, target, engagement):
        sel = engagement["selectors"].get(kind)
        if not sel: return False
        url = self._resolve_url(target, engagement)
        if url: await self.browser.navigate(url)
        await self.browser.safe_click(sel)
        return True

    # ----- helpers ----------------------------------------------------------

    def link_account(self, provider: str) -> bool:
        # Drives OAuth. The target profile MUST supply the flow's button
        # selector ('engagement.selectors.link_<provider>') and a post-link
        # success indicator. The skill itself stays vocabulary-free.
        raise NotImplementedError(
            "Engagement.link_account must be configured per target — see "
            "engagement.selectors.link_* in the target profile."
        )

    def _resolve_url(self, target, engagement, key="base_url"):
        url = target or engagement.get(key)
        handle = engagement.get("handle", "")
        return url.format(handle=handle) if url and "{handle}" in url else url

    async def _daily_cap_hit(self, kind: str, engagement: dict) -> bool:
        cap = engagement.get("rate", {}).get("daily_caps", {}).get(kind)
        if cap is None:
            return False
        used = await self.memory.engagement_count_today(kind)
        return used >= cap
```

## Notifier Integration

`Engagement` does **not** import any chat platform. When the operator wants
referral broadcasts, alerts, or status messages emitted off-target, it
delegates to the runtime-configured `communicator` adapter (see
`tools/communicator/TOOL.md`).

## Anti-Detection Notes

- Always respect `rate.inter_action_seconds`.
- Treat `rate.daily_caps` as **the absolute ceiling** — operators should set
  caps to the minimum that satisfies the task line item.
- Reuse the same browser context as manual browsing; cookies, fingerprints,
  and prior history matter for whatever channel is targeted.

## Privacy

- Uses the operator's existing session for any third-party channel.
- Never creates new accounts.
- Never engages with anything outside `engagement.handle` / `engagement.targets`.
- No mass actions. Daily caps are enforced before the click is dispatched.
