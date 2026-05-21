---
name: wallet-extension
version: 1.1.0
type: extension-automation
language: python
dependencies: [playwright, web3, eth-account]
---

# Wallet Extension Tool

## Overview

Automates a browser-injected wallet extension end-to-end: install, unlock,
connect to dApps, approve transactions, switch networks, sign messages.

The tool is **backend-agnostic**. The installer + driver pair plug into a
registry; the operator chooses which extension to load. None of the runtime
code path imports a specific brand.

## Supported Backends

| Backend  | `wallet.backend` | Status   | Notes |
|----------|------------------|----------|-------|
| MetaMask | `metamask`       | default  | EVM only. Works for testnet + mainnet. |
| Rabby    | `rabby`          | stable   | EVM only. Better tx introspection UX. |
| Phantom  | `phantom`        | preview  | Solana / EVM. Solana RPC adapter must also be enabled. |
| _custom_ | `custom:<name>`  | optional | Drop a module in `src/tools/wallet_backends/` and register. |

Switching backends is a one-line config change:

```yaml
wallet:
  backend: rabby                       # metamask | rabby | phantom | custom:<name>
  extension_path: ./extensions/rabby
```

## Why Pluggable?

The previous iteration hardcoded MetaMask Flask. That:

- coupled CAPY to one vertical (EVM testnets),
- broke whenever the operator targeted an L1 outside EVM,
- forced a `chmod +x install_metamask.sh` step that wasn't relevant on Solana,
  Cosmos, Bitcoin, or pure-web targets.

The new contract pushes UI quirks into `WalletBackend` implementations and the
runtime just calls the contract.

## Setup

```bash
# Install Python deps (already in requirements.txt).
pip install playwright web3 eth-account

# Pull whichever extension you want, then point config.extension_path at it.
./scripts/install_wallet_extension.sh metamask         # or: rabby | phantom
```

`install_wallet_extension.sh` reads the backend name and pulls the official
build into `./extensions/<backend>/`. The script does NOT hardcode MetaMask;
it dispatches via `backend` arg.

## Configuration

```yaml
wallet:
  backend: metamask                              # see table above
  extension_path: ./extensions/metamask-flask
  password: ${KEYSTORE_PASSWORD}                 # AES key for keystore unlock
  keystore_path: ./data/keystores/active.json    # v3 keystore (encrypt_keystore output)
  watched_tokens:                                # optional balance watchlist
    usdc: 0xA0b8...eb48
  networks:
    base-sepolia:
      chain_family: evm
      chain_id: 84532
      rpc: https://sepolia.base.org
      symbol: ETH
      explorer: https://sepolia.basescan.org
```

> `seed_phrase_encrypted` from v2 is no longer used; the runtime imports an
> account from the encrypted **keystore** (`setup_keystore.py`). The keystore
> is opened in-memory on boot and never persisted in plaintext.

## API Contract

```python
from src.tools.wallet_manager import WalletManager, WALLET_BACKENDS

WALLET_BACKENDS    # -> {"metamask", "rabby", "phantom"} (plus any custom)

class WalletManager:
    backend: str

    async def setup(*, keystore: dict, password: str) -> None
    async def connect_to_dapp() -> bool
    async def approve_transaction(*, safety_check: bool = True, timeout: int = 60) -> dict
    async def reject_transaction() -> bool
    async def switch_network(chain_ref: str) -> bool
    async def sign_message(message: str) -> str
    async def get_address() -> str
    async def add_network(config: dict) -> bool
    async def list_backends() -> list[str]        # passthrough to registry
```

## Direct RPC Fallback

For read-only ops (balances, allowances, contract calls), bypass the
extension and talk to `rpc-client` directly. The wallet driver is only
required when a user-signed action is needed.

```python
from src.tools.rpc import RpcClient
rpc      = RpcClient(network="base-sepolia")
balance  = await rpc.get_native_balance(address)
```

## Security

- Keystore: v3 JSON, AES-256-GCM, key derived via Argon2id from the password.
- Password lives only in process memory, never in the keystore.
- `setup_keystore.py` reads the seed/key from stdin (`--stdin` mode) so it
  never appears in shell history.
- The extension is sandboxed by Chromium's profile dir; the runtime never
  writes private keys back to the extension storage.
- Transactions are gated by `_tx_safe()` (chain_id + value caps from
  `config.wallet`).

## Multi-Chain Outlook

EVM is the only chain family with a shipped `RpcClient` today. Adding
Solana/Cosmos/Bitcoin support is:

1. Implement the `WalletBackend` contract for the matching extension.
2. Provide an `RpcClient` adapter with the same async surface.
3. Register both in `WALLET_BACKENDS` / `RPC_BACKENDS`.

Until those land, set `target_cfg.chain_family` to `evm` for chain-aware
targets or `none` for pure-web/mobile targets.

## Off-Limits

- No reference to specific marketing channels, dApp invites, gear, PvE/PvP,
  zones, or any other domain-specific vocabulary.
- No third-party Discord invite links anywhere in this tool — alerts go
  through the configured `communicator` adapter, not a hardcoded server.
