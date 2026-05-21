"""BrowserHarness — Playwright browser with anti-detection + extension loading.

Browser settings come from `browser.*` in `config.yaml`. Wallet
extensions are loaded from `extension_path` (or
`extensions[*].path`). The harness is wallet-backend-agnostic — it
just loads the directory you point it at and lets `WalletManager`
drive popups.
"""

from __future__ import annotations

import asyncio
import random
from pathlib import Path
from typing import Any

from playwright.async_api import async_playwright, BrowserContext, Page

from src.utils.config import load_config, DATA_DIR, PROJECT_ROOT
from src.utils.logger import get_logger

log = get_logger("tools.browser")


class BrowserHarness:
    """Manages a persistent Playwright browser context with optional
    wallet-extension support and anti-detection patches."""

    def __init__(self):
        cfg = load_config()
        browser_cfg = cfg.get("browser", {})
        self._headless = browser_cfg.get("headless", False)
        self._viewport = browser_cfg.get("viewport", {"width": 1920, "height": 1080})
        self._user_agent = browser_cfg.get("user_agent", "")
        self._locale = browser_cfg.get("locale", "en-US")
        self._timezone = browser_cfg.get("timezone", "UTC")

        # Extension loading. Accepts either:
        #   browser.extension_path: "extensions/metamask"     (single)
        #   browser.extensions: [{ "path": "extensions/x" }]  (list of dicts or strings)
        ext_paths: list[str] = []
        single = browser_cfg.get("extension_path")
        if single:
            ext_paths.append(str(PROJECT_ROOT / single))
        for entry in browser_cfg.get("extensions", []) or []:
            if isinstance(entry, dict) and entry.get("path"):
                ext_paths.append(str(PROJECT_ROOT / entry["path"]))
            elif isinstance(entry, str):
                ext_paths.append(str(PROJECT_ROOT / entry))
        self._extension_paths = [p for p in ext_paths if Path(p).exists()]

        self._state_path = str(DATA_DIR / "browser_state.json")
        self._screenshots_dir = DATA_DIR / "screenshots"
        self._screenshots_dir.mkdir(parents=True, exist_ok=True)

        self._playwright = None
        self._browser = None
        self.context: BrowserContext | None = None
        self.page: Page | None = None

    async def launch(self) -> None:
        """Launch the browser with persistent context + configured extensions."""
        self._playwright = await async_playwright().start()

        args = [
            "--disable-blink-features=AutomationControlled",
            "--no-first-run",
            "--disable-dev-shm-usage",
        ]
        if self._extension_paths:
            joined = ",".join(self._extension_paths)
            args.append(f"--disable-extensions-except={joined}")
            args.append(f"--load-extension={joined}")
            forced_headed = True
            log.info(
                "Loading %d browser extension(s); forcing headed Chromium",
                len(self._extension_paths),
            )
        else:
            forced_headed = False

        self.context = await self._playwright.chromium.launch_persistent_context(
            user_data_dir=str(DATA_DIR / "browser_profile"),
            # Extensions require headed mode; CI/server can wrap us in Xvfb.
            headless=False if forced_headed else self._headless,
            args=args,
            viewport=self._viewport,
            user_agent=self._user_agent or None,
            locale=self._locale,
            timezone_id=self._timezone,
        )

        # Anti-detection patches on every page.
        for page in self.context.pages:
            await self._apply_stealth(page)
        self.context.on("page", lambda p: asyncio.create_task(self._apply_stealth(p)))
        self.page = (
            self.context.pages[0]
            if self.context.pages
            else await self.context.new_page()
        )
        log.info("Browser launched (pages=%d)", len(self.context.pages))

    async def _apply_stealth(self, page: Page) -> None:
        try:
            await page.add_init_script(
                """
                Object.defineProperty(navigator, 'webdriver', {get: () => undefined});
                window.chrome = {runtime: {}};
                """
            )
        except Exception:
            pass

    async def navigate(self, url: str, wait_until: str = "domcontentloaded") -> None:
        """Navigate to URL with a small randomised delay."""
        await asyncio.sleep(0.5 + random.random() * 1.5)
        await self.page.goto(url, wait_until=wait_until, timeout=30000)
        log.info("Navigated to %s", url)

    async def safe_click(self, selector: str, timeout: int = 5000) -> bool:
        """Click element if it appears, return success."""
        try:
            el = await self.page.wait_for_selector(selector, timeout=timeout)
            if el:
                await asyncio.sleep(0.2 + random.random() * 0.5)
                await el.click()
                return True
        except Exception:
            pass
        return False

    async def wait_for_selector(self, selector: str, timeout: int = 10000):
        try:
            return await self.page.wait_for_selector(selector, timeout=timeout)
        except Exception:
            return None

    async def extract_text(self, selector: str) -> str | None:
        if not selector:
            return None
        try:
            el = await self.page.query_selector(selector)
            if el:
                return await el.text_content()
        except Exception:
            pass
        return None

    async def get_page_text(self) -> str:
        try:
            return await self.page.inner_text("body")
        except Exception:
            return ""

    async def screenshot(self, name: str) -> str:
        path = self._screenshots_dir / f"{name}.png"
        try:
            await self.page.screenshot(path=str(path), full_page=False)
            log.info("Screenshot: %s", path)
        except Exception as e:
            log.error("Screenshot failed: %s", e)
        return str(path)

    async def close(self) -> None:
        if self.context:
            try:
                await self.context.close()
            except Exception:
                pass
        if self._playwright:
            await self._playwright.stop()
        log.info("Browser closed")
