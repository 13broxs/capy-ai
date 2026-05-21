"""CommunicatorAgent — external engagement automation.

Replaces the old `SocializerAgent`. Domain-neutral facade over external
platforms. The default backend is "x" (Twitter/X) because that's the
most common engagement surface, but the platform name + base URL + per-
action selectors all come from the active target profile so any
platform that exposes a browseable feed (Farcaster, Lens, Bluesky,
LinkedIn, a custom community forum) can be driven by the same agent.
"""

from __future__ import annotations

import asyncio
import random
from typing import Any

from src.agents.base import BaseAgent
from src.utils.targets import (
    get_active_target_config,
    get_target_selector,
    has_target_capability,
)
from src.utils.types import AgentName


# Per-platform base URL fallbacks. Operator can override entirely via
# `engagement.base_url`. Other platforms can be added in the catalog
# without code changes.
PLATFORM_BASE_URLS: dict[str, str] = {
    "x": "https://x.com",
    "twitter": "https://x.com",
    "farcaster": "https://warpcast.com",
    "lens": "https://hey.xyz",
    "bluesky": "https://bsky.app",
    "linkedin": "https://www.linkedin.com",
}


class CommunicatorAgent(BaseAgent):
    """Completes engagement tasks (like / share / repost) on the configured
    platform using the human session cookies that already live in the
    persistent browser context.
    """

    agent_name = AgentName.COMMUNICATOR

    async def _execute(self, **kwargs) -> dict[str, Any]:
        target = get_active_target_config()
        if not has_target_capability(target, "engagement"):
            return {"notes": "Active target does not enable engagement."}

        engagement_cfg = target.get("engagement") or target.get("social") or {}
        handle = (engagement_cfg.get("handle") or "").strip("@")
        if not handle:
            return {"notes": "Active target has no engagement handle configured."}

        platform = (engagement_cfg.get("platform") or "x").lower()
        base_url = engagement_cfg.get("base_url") or PLATFORM_BASE_URLS.get(platform, "")
        if not base_url:
            return {"notes": f"Unknown engagement platform '{platform}' and no base_url set."}

        profile_url = engagement_cfg.get("profile_url") or f"{base_url}/{handle}"

        await self.browser.navigate(profile_url)
        await asyncio.sleep(3)

        # Detect logged-out state with platform-agnostic heuristics.
        page_text = await self.browser.get_page_text()
        if all(kw in (page_text or "") for kw in ("Log in", "Sign up")):
            return {"notes": f"{platform} session not authenticated"}

        # Pull configured selectors for this platform/target.
        item_selector = get_target_selector(target, "engagement", "post_article") \
            or get_target_selector(target, "engagement", "tweet_article")
        if not item_selector:
            return {"notes": "No post-article selector configured."}

        articles = await self.browser.page.query_selector_all(item_selector)
        if not articles:
            return {"notes": "No posts found on profile."}

        results: dict[str, bool] = {}

        # Like
        like_button = get_target_selector(target, "engagement", "like_button")
        liked_button = get_target_selector(target, "engagement", "liked_button")
        if like_button:
            for article in articles[:3]:
                already_liked = liked_button and await article.query_selector(liked_button)
                if already_liked:
                    continue
                like_btn = await article.query_selector(like_button)
                if like_btn:
                    await self._delay()
                    await like_btn.click()
                    results["like"] = True
                    self._actions += 1
                    break
            await self._delay(3, 8)

        # Repost / retweet
        repost_button = get_target_selector(target, "engagement", "repost_button") \
            or get_target_selector(target, "engagement", "retweet_button")
        repost_confirm = get_target_selector(target, "engagement", "repost_confirm") \
            or get_target_selector(target, "engagement", "retweet_confirm")
        if repost_button:
            for article in articles[:3]:
                btn = await article.query_selector(repost_button)
                if btn:
                    await self._delay()
                    await btn.click()
                    await asyncio.sleep(1)
                    if repost_confirm:
                        confirm = await self.browser.page.wait_for_selector(
                            repost_confirm, timeout=5000
                        )
                        if confirm:
                            await confirm.click()
                            results["repost"] = True
                            self._actions += 1
                    break
            await self._delay(3, 8)

        # Share / copy link
        share_button = get_target_selector(target, "engagement", "share_button")
        copy_link = get_target_selector(target, "engagement", "copy_link")
        if share_button and articles:
            btn = await articles[0].query_selector(share_button)
            if btn:
                await self._delay()
                await btn.click()
                await asyncio.sleep(1)
                if copy_link:
                    copy = await self.browser.page.wait_for_selector(copy_link, timeout=3000)
                    if copy:
                        await copy.click()
                        results["share"] = True
                        self._actions += 1

        # Record as a single engagement operation.
        await self.memory.record_operation(
            operation_type="engagement",
            outcome="success" if results else "skipped",
            target_id=target.get("id"),
            context=platform,
            payload={"handle": handle, "actions": results},
        )

        return {"notes": f"Engagement[{platform}]: {results}"}

    async def _delay(self, min_s: float = 1.0, max_s: float = 3.0) -> None:
        await asyncio.sleep(min_s + random.random() * (max_s - min_s))
