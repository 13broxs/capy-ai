---
name: rpc-client
version: 1.1.0
type: rpc
language: python
dependencies: [web3, aiohttp, eth-account]
---

# RPC Client Tool

## Overview

Asynchronous chain client for direct blockchain reads/writes. Used by
WorkerAgent, WatcherAgent, and ProgressMonitor whenever browser-driven
interaction is unnecessary (faster, more reliable for balance lookups, token
metadata, allowance checks, transaction broadcasting).

The tool is single-family today (EVM) but the API surface is structured so a
non-EVM adapter can be dropped in without touching call sites.

## Capabilities

- Multi-URL **failover**: rotates through `chains.<network>.rpc_urls` on
  transport error.
- Async retry via `async_retry` (decorator over `httpx.HTTPError` +
  `CapyError.RPCError`).
- Decimal-correct ERC20 balance/allowance (no float drift).
- Lightweight contract-call helper (`call(method, args, abi)`).
- Gas estimation, tx broadcasting, receipt polling.

## Installation

```bash
pip install web3 aiohttp eth-account
```

## Configuration

```yaml
networks:
  base-sepolia:
    chain_family: evm
    chain_id: 84532
    rpc_urls:
      - https://sepolia.base.org
      - https://base-sepolia.g.alchemy.com/v2/${ALCHEMY_KEY}
    explorer_api: https://api-sepolia.basescan.org/api

  ethereum-sepolia:
    chain_family: evm
    chain_id: 11155111
    rpc_urls:
      - https://sepolia.infura.io/v3/${INFURA_KEY}
    explorer_api: https://api-sepolia.etherscan.io/api
```

`chain_family` declares the adapter; only `evm` ships with CAPY v3.

## API

```python
from src.tools.rpc import RpcClient

class RpcClient:
    network: str
    chain_family: str             # "evm"  (more later)

    async def get_native_balance(address: str) -> Decimal
    async def get_token_balance(token_ref: str, address: str) -> Decimal
    async def get_token_metadata(token_ref: str) -> dict
    async def get_token_supply(token_ref: str) -> Decimal
    async def get_transaction(tx_hash: str) -> dict
    async def get_block_number() -> int
    async def call(address: str, abi: list, method: str, args: list) -> Any
    async def estimate_gas(tx: dict) -> int
    async def get_gas_price() -> int
    async def encode_erc20_approve(token_ref: str, spender: str, amount: int) -> dict
    async def broadcast_raw(tx: dict) -> str          # returns tx hash
    async def wait_for_receipt(tx_hash: str, *, timeout: int = 90) -> dict
```

## Failover

The client iterates `rpc_urls` per call. If a URL returns a transport error or
HTTP 5xx, it advances to the next URL and retries (`async_retry`,
exponential backoff). If all URLs fail, the call raises `CapyError.RPCError`
and the caller surfaces a `WatcherAgent` alert via the communicator.

## Usage Examples

```python
rpc = RpcClient("base-sepolia")

# native balance
native = await rpc.get_native_balance(address)

# arbitrary ERC20 balance (decimals normalised)
balance = await rpc.get_token_balance(token_address, address)

# reserve-pct check used by ProgressMonitor
supply  = await rpc.get_token_supply(target_token)
reserve = await rpc.get_token_balance(target_token, vault_address)
reserve_pct = float(reserve / supply) if supply else 0.0

# broadcast a tx the wallet driver pre-signed
tx_hash = await rpc.broadcast_raw(signed_tx)
receipt = await rpc.wait_for_receipt(tx_hash)
```

## Fallback Strategy

1. Pick `rpc_urls[0]`. 2. On transport error, rotate. 3. After `len(urls)`
attempts, raise `CapyError.RPCError`. 4. Caller logs to
`MemoryBackend.log_error` and emits a communicator alert.

## Multi-Chain Outlook

Adding Solana/Cosmos/Bitcoin = subclass `RpcClient`, register under
`RPC_BACKENDS`, expose the same async surface (`get_native_balance`,
`get_token_balance`, `broadcast_raw`, etc.). The caller code path stays
unchanged.

## Off-Limits

- No project-specific contract addresses, no zone-specific reads, no
  head-to-head bracket logic — this tool is pure RPC plumbing.
- Token references are **operator-supplied strings**, never hardcoded.
