"""WalletManager — browser-wallet extension automation.

Backend-agnostic. The default `WALLET_EXTENSION_BACKEND` is `metamask`,
which carries selectors that match MetaMask and MetaMask Flask. Other
extensions can be plugged in by adding a new entry to
`WalletManager.BACKENDS` and pointing `WALLET_EXTENSION_BACKEND` (env
var) or `wallet.extension_backend` (config) at the new key.
"""

from __future__ import annotations

import asyncio
import os
from copy import deepcopy
from typing import Any

from src.utils.logger import get_logger

log = get_logger("tools.wallet")


# Per-backend selector bundles. Add a new entry to onboard a new wallet
# extension without touching agent code.
WALLET_BACKENDS: dict[str, dict[str, str]] = {
    "metamask": {
        "approve": 'button:has-text("Confirm"), button:has-text("Approve"), '
                   'button[data-testid="confirm-footer-button"]',
        "reject": 'button:has-text("Reject"), button:has-text("Cancel"), '
                  'button[data-testid="confirm-footer-cancel-button"]',
        "connect_approve": 'button:has-text("Connect"), button:has-text("Next")',
        "sign_approve": 'button:has-text("Sign"), button:has-text("Approve")',
        "switch_network": 'button:has-text("Switch network"), button:has-text("Approve")',
        "password_input": 'input[type="password"]',
        "unlock_button": 'button:has-text("Unlock")',
        "popup_marker": "chrome-extension://",
    },
    "rabby": {
        "approve": 'button:has-text("Confirm"), button:has-text("Sign")',
        "reject": 'button:has-text("Reject"), button:has-text("Cancel")',
        "connect_approve": 'button:has-text("Connect"), button:has-text("Next")',
        "sign_approve": 'button:has-text("Sign"), button:has-text("Confirm")',
        "switch_network": 'button:has-text("Switch")',
        "password_input": 'input[type="password"]',
        "unlock_button": 'button:has-text("Unlock"), button:has-text("Open")',
        "popup_marker": "chrome-extension://",
    },
    "phantom": {  # Solana wallet, not the legacy project codename.
        "approve": 'button:has-text("Approve"), button:has-text("Confirm")',
        "reject": 'button:has-text("Cancel"), button:has-text("Reject")',
        "connect_approve": 'button:has-text("Connect")',
        "sign_approve": 'button:has-text("Sign"), button:has-text("Approve")',
        "switch_network": 'button:has-text("Switch")',
        "password_input": 'input[type="password"]',
        "unlock_button": 'button:has-text("Unlock")',
        "popup_marker": "chrome-extension://",
    },
}

DEFAULT_BACKEND = "metamask"


def resolve_backend(name: str | None = None) -> dict[str, str]:
    """Return the selector bundle for a wallet backend by name."""
    backend = (
        name
        or os.environ.get("WALLET_EXTENSION_BACKEND")
        or DEFAULT_BACKEND
    ).lower()
    return deepcopy(WALLET_BACKENDS.get(backend, WALLET_BACKENDS[DEFAULT_BACKEND]))


class WalletManager:
    """Automate browser-wallet popups (approve / reject / unlock / switch).

    Selectors are backend-driven so the same agent code works with
    MetaMask, MetaMask Flask, Rabby, Phantom (Solana), etc.
    """

    def __init__(self, browser_context, backend: str | None = None,
                 overrides: dict[str, str] | None = None):
        self._ctx = browser_context
        self.backend_name = backend or os.environ.get(
            "WALLET_EXTENSION_BACKEND", DEFAULT_BACKEND
        )
        self.selectors = resolve_backend(self.backend_name)
        if overrides:
            self.selectors.update(overrides)

    # Backwards-compat property; older code reads SELECTORS as a class attr.
    @property
    def SELECTORS(self) -> dict[str, str]:  # noqa: N802 - kept for legacy callers
        return self.selectors

    async def approve_transaction(self, timeout_ms: int = 10000) -> bool:
        """Find the wallet popup and approve the pending transaction."""
        popup = await self._find_popup(timeout_ms)
        if not popup:
            return False
        try:
            await asyncio.sleep(1)
            for sel_key in ("approve", "sign_approve"):
                selector = self.selectors.get(sel_key)
                if not selector:
                    continue
                btn = await popup.query_selector(selector)
                if btn:
                    await btn.click()
                    log.info("Transaction approved (%s)", self.backend_name)
                    return True
        except Exception as e:
            log.error("Approve failed: %s", e)
        return False

    async def reject_transaction(self) -> bool:
        popup = await self._find_popup(5000)
        if not popup:
            return False
        try:
            btn = await popup.query_selector(self.selectors["reject"])
            if btn:
                await btn.click()
                log.info("Transaction rejected (%s)", self.backend_name)
                return True
        except Exception as e:
            log.error("Reject failed: %s", e)
        return False

    async def approve_connection(self) -> bool:
        popup = await self._find_popup(10000)
        if not popup:
            return False
        try:
            for _ in range(2):
                btn = await popup.query_selector(self.selectors["connect_approve"])
                if btn:
                    await btn.click()
                    await asyncio.sleep(1)
            log.info("Connection approved (%s)", self.backend_name)
            return True
        except Exception as e:
            log.error("Connection approve failed: %s", e)
        return False

    async def switch_network(self) -> bool:
        popup = await self._find_popup(5000)
        if not popup:
            return False
        try:
            btn = await popup.query_selector(self.selectors["switch_network"])
            if btn:
                await btn.click()
                log.info("Network switched (%s)", self.backend_name)
                return True
        except Exception as e:
            log.error("Network switch failed: %s", e)
        return False

    async def unlock(self, password: str) -> bool:
        popup = await self._find_popup(5000)
        if not popup:
            return False
        try:
            inp = await popup.query_selector(self.selectors["password_input"])
            if inp:
                await inp.fill(password)
                btn = await popup.query_selector(self.selectors["unlock_button"])
                if btn:
                    await btn.click()
                    log.info("Wallet unlocked (%s)", self.backend_name)
                    return True
        except Exception as e:
            log.error("Unlock failed: %s", e)
        return False

    async def _find_popup(self, timeout_ms: int = 10000):
        """Find the wallet extension popup page."""
        deadline = asyncio.get_event_loop().time() + timeout_ms / 1000
        marker = self.selectors.get("popup_marker", "chrome-extension://")
        while asyncio.get_event_loop().time() < deadline:
            for page in self._ctx.pages:
                if marker in page.url:
                    return page
            await asyncio.sleep(0.5)
        return None

    # Backwards-compatible private alias.
    async def _find_metamask_popup(self, timeout_ms: int = 10000):
        return await self._find_popup(timeout_ms)
