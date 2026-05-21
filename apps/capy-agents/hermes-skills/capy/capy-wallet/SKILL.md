---
name: capy-wallet
description: "Monitor and manage the CAPY wallet, gas, native reserve, and faucets."
tags: [capy, wallet, gas, reserve, faucet, pluggable-backend]
platforms: [linux]
---
# CAPY Wallet Management

Monitor wallet health, gas levels, on-target reserve, and auto-claim faucets.
Wallet backend is **pluggable** (MetaMask / Rabby / Phantom / custom); the
orchestrator never hardcodes a brand.

## When to Use

- User asks about wallet balance, gas, native reserve.
- User says "check wallet", "claim faucet", "claim gas", "claim native".
- User asks about token supply, allowance, or reserve %.

## Check Wallet Status

```bash
cd /home/capy/capy-agents && source .venv/bin/activate
python -c "
import asyncio
from src.memory.sqlite import MemoryBackend

async def main():
    m = MemoryBackend()
    await m.connect()
    state = await m.get_latest_resource_state()
    if state:
        print(f'Native: {state.get(\"native_balance\", 0):.4f}')
        print(f'Reserve: {state.get(\"native_balance_pct\", 0):.1%}')
        print(f'Consecutive failures: {state.get(\"consecutive_failures\", 0)}')
    else:
        print('No resource state recorded yet')
    await m.close()

asyncio.run(main())
"
```

## Thresholds (defaults; override in `config.yaml.thresholds`)

- **gas_critical**            < 0.005 native → WatcherAgent auto-claims
  faucet.
- **reserve_pct_critical**    < 0.05 → decision cycle disabled.
- **reserve_pct_warning**     < 0.10 → strategist limits high-stakes
  decisions.
- **reserve_pct_comfortable** > 0.15 → full operations.

## Wallet Setup

```bash
cd /home/capy/capy-agents && source .venv/bin/activate

# Generate new keystore (interactive).
python setup_keystore.py

# Import existing private key via stdin (never appears in shell history).
python setup_keystore.py --stdin

# Show current address (no key access).
python setup_keystore.py --show-address
```

`setup_keystore.py` writes a v3 JSON keystore (AES-256-GCM, Argon2id KDF)
into `data/keystores/active.json`. The seed/key is never persisted in
plaintext.

## Faucets

Faucets are operator-supplied per network. See
`config/config.yaml.networks.<chain>.faucets`. WatcherAgent auto-claims when
`native_balance < gas_critical`. Captcha-protected faucets surface an alert
via the configured communicator instead of silently failing.

## Wallet Backend

Choose the backend in `config/config.yaml.wallet.backend`:

| Backend  | Status   | Notes |
|----------|----------|-------|
| metamask | default  | EVM only. Works for testnet + mainnet. |
| rabby    | stable   | EVM only. Better tx introspection. |
| phantom  | preview  | Solana / EVM. Requires Solana RPC adapter. |
| custom:* | optional | Drop a module under `src/tools/wallet_backends/`. |

Install the chosen extension once via:

```bash
./scripts/install_wallet_extension.sh metamask   # or rabby | phantom
```

WalletManager auto-approves transactions during workflow / decision /
task / engagement cycles **only** when the tx passes `_tx_safe`
(chain-id match + value cap).

## Off-Limits

- No reference to PvE/PvP/gear/zones — those are removed.
- No hardcoded MetaMask coupling; selecting a backend is one config line.
- No private key ever leaves the keystore in plaintext.
