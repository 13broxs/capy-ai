---
name: faucet
version: 1.1.0
type: http-automation
language: python
dependencies: [playwright, httpx]
---

# Faucet Tool

## Overview

Drives operator-configured testnet faucets to keep gas above the watermark.
Manages cooldowns, rotates through configured providers, and reports back
through the `communicator` adapter when all faucets are dry.

The faucet registry is **operator-supplied**. CAPY does not embed any specific
faucet endpoint; the table below is an example for a Base-Sepolia EVM target.
Other chains/families add their own block.

## Example Registry (Base Sepolia / EVM)

| Faucet     | URL                                          | Amount  | Cooldown | Method   |
|------------|----------------------------------------------|---------|----------|----------|
| Alchemy    | `https://www.alchemy.com/faucets/base-sepolia` | 0.1 ETH | 24h      | Web form |
| QuickNode  | `https://faucet.quicknode.com/base/sepolia`  | 0.1 ETH | 12h      | Web form |
| Chainlink  | `https://faucets.chain.link/base-sepolia`    | 0.1 ETH | 24h      | Web form |

For Solana / Cosmos / Bitcoin targets, register their respective faucets in
the same shape:

```yaml
faucets:
  base-sepolia.alchemy:
    chain_ref: base-sepolia
    url: https://www.alchemy.com/faucets/base-sepolia
    amount_native: 0.1
    cooldown_hours: 24
    method: web_form
    requires_captcha: true
```

## API

```python
from src.tools.faucet import FaucetRegistry

class FaucetRegistry:
    async def claim(faucet_id: str, *, address: str, browser=None) -> bool
    async def claim_all_available(address: str, *, browser=None) -> dict
    async def cooldowns() -> dict[str, dict]        # {id: {ready: bool, ready_at: iso, last_at: iso}}
    async def cooldowns_ready() -> list[FaucetEntry]
    async def balance_after_claims(address: str) -> Decimal
    def register(entry: FaucetEntry) -> None        # custom adapters
```

`FaucetEntry` carries the shape from config (`url`, `amount_native`,
`cooldown_hours`, `method`, `requires_captcha`, optional `headers/params`
for HTTP-only faucets, optional `selectors{}` for web-form faucets).

## Claim Strategy

```python
async def ensure_gas_budget(wallet, faucets, *, min_native=0.01):
    native = await wallet.get_native_balance()
    if native >= min_native:
        return native
    await faucets.claim_all_available(wallet.address, browser=wallet.browser)
    await asyncio.sleep(30)                              # let faucets propagate
    native = await wallet.get_native_balance()
    if native < min_native:
        await communicator.alert(
            severity="critical",
            message=f"Low gas ({native}). All faucets on cooldown.",
        )
    return native
```

## Captcha Handling

Faucets fall into three buckets:

1. **Captcha-free**          — tried first.
2. **Manual captcha**        — agent navigates, screenshots, then alerts the
   operator via the configured communicator channel.
3. **Solver service**        — optional; the registry can register a custom
   `captcha_solver` callback. CAPY does **not** bundle one (cost + reliability).

## Cooldowns

- Tracked locally in `data/faucet_state.json` (filesystem), keyed by
  `(faucet_id, address)`.
- The faucet UI is **not** trusted for cooldown state; some providers reset
  badges optimistically.
- `cooldowns_ready()` returns only entries whose `last_at + cooldown_hours <
  now_utc()`.

## Off-Limits

- No hardcoded faucet endpoints in source. All faucets come from
  `config/config.yaml.faucets`.
- No fall-back to any third-party paid service unless the operator explicitly
  registers it.
- The tool never drains a faucet for a wallet other than `wallet.address`.
