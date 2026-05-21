---
name: browser-harness
version: 1.1.0
type: playwright
language: python
dependencies: [playwright, asyncio]
---

# Browser Harness Tool

## Overview

Playwright-based browser automation. Provides persistent sessions, pluggable
extension loading (wallet, password manager, ad-blocker, anti-fingerprint),
anti-detection wiring, and the screenshot pipeline used by every interactive
skill.

The harness is **extension-agnostic**. The operator declares which extensions
to load in `config.browser.extensions[]`; the harness loads them as-is.

## Installation

```bash
pip install playwright
playwright install chromium
```

## Configuration

```yaml
browser:
  engine: chromium
  headless: false
  viewport: [1920, 1080]
  user_agent: "Mozilla/5.0 (X11; Linux x86_64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/126.0.0.0 Safari/537.36"
  locale: en-US
  timezone: UTC
  state_path: ./data/browser_state.json
  screenshots_dir: ./data/screenshots/
  extensions:
    - path: ./extensions/metamask-flask    # or rabby, or phantom, or anything else
  args:
    - --disable-blink-features=AutomationControlled
    - --disable-features=IsolateOrigins,site-per-process
```

## API

```python
class BrowserHarness:
    async def launch(config) -> BrowserHarness
    async def navigate(url: str) -> None
    async def safe_click(selector: str) -> None
    async def type_text(selector: str, text: str) -> None
    async def screenshot(name: str) -> str           # returns path
    async def extract_text(selector: str) -> str
    async def extract_number(selector: str) -> float
    async def extract_collection(selector: str) -> list[dict]
    async def wait_for(selector: str, timeout: int) -> Element
    async def wait_for_navigation() -> None
    async def save_state() -> None
    async def close() -> None
```

## Extension Loading

```python
ext_args = []
for ext in config["browser"].get("extensions", []):
    ext_args.append(f"--disable-extensions-except={ext['path']}")
    ext_args.append(f"--load-extension={ext['path']}")

context = await browser.new_context(args=ext_args, ...)
```

CAPY ships sample extension configs for **MetaMask, Rabby, Phantom** and
expects the operator to pick one. Adding a new extension is a config-only
change; no harness code is touched.

## Key Patterns

- Persistent state (`browser_state.json` survives restart).
- Anti-detection (no webdriver flag, natural timings, jittered mouse).
- Screenshot audit trail (before/after every wallet approval & every
  decision).
- Graceful error handling (retry on element-not-found with backoff).
- Rate limiting (`RateLimiter` token bucket, configured per-operation).

## Off-Limits

- No hardcoded vertical names, no hardcoded selectors, no
  `discord.gg/microfun` invite, no PvE/PvP/zone references — those belong to
  target profiles, never to the harness.
