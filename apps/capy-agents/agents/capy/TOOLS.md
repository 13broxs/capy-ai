---
name: CAPY Tool Awareness
version: 1.0.0
created: 2026-05-21
---

# Tool Awareness

## CAPY can do directly (in the agent VM / runtime)

✅ Drive Playwright Chromium with persistent context + wallet extensions
✅ Call any of 9 LLM providers (Anthropic native + OpenAI / OpenRouter /
   Groq / DeepSeek / Kimi / Together / Gemini / OpenCode) via
   `MultiProviderClient`
✅ Async EVM RPC (multi-URL failover, retry, decimal-correct ERC-20)
✅ Encrypt / decrypt v3 keystore (`eth_account.Account.encrypt`)
✅ Persist SQLite memory (`MemoryBackend.connect()`)
✅ Schedule cycles via APScheduler (cron + interval)
✅ Send Telegram alerts + daily reports
✅ Run `SelfAudit.run(hours=24)` and emit findings
✅ Build x3 debug payloads on unrecoverable error
✅ Auto-claim configured testnet faucets

## CAPY relies on operator-side setup

⚡ Browser wallet extension install — operator runs
   `scripts/install_wallet_extension.sh <backend>`
⚡ Session cookies for engagement platform (X / Discord / Farcaster /
   …) — operator runs a one-time manual login in the persistent
   Chromium profile
⚡ Per-target selector mapping — operator fills
   `config/config.yaml > targets.catalog.<id>.selectors`
⚡ Provider API keys — operator fills `config/.env`
⚡ Telegram bot token + chat id — operator creates via @BotFather

## Default Stack

```
OS:          Ubuntu 22.04 / 24.04
Runtime:     Python 3.10+
Browser:     Chromium via Playwright
Display:     Xvfb :99 (forced when extensions are loaded)
Memory:      SQLite (async via aiosqlite)
Process:     systemd unit (systemd/capy.service)
Notifier:    Telegram Bot API
```

## Security defaults (always applied)

- Secrets via `config/.env` — never hardcoded, never logged
- Wallet private key encrypted at rest as v3 keystore (scrypt)
- HTTPS for all outbound API calls
- Rate limiting baked into `tools/browser.py` + `RateLimiter` pattern
- `security.testnet_only: true` blocks mainnet contract addresses
- `require_human_for: ["new_target_onboard", "mainnet_action", ...]`
  surfaces operator-confirmation prompts
