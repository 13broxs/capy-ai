---
name: wallet-operations
version: 1.1.0
agent: capy
triggers: [connect_wallet, sign_tx, approve_token, check_balance, claim_faucet]
tools: [wallet-extension, rpc-client, faucet]
autonomy: auto
---

# Wallet Operations Skill

## Purpose

All on-chain interactions: connecting an injected wallet extension to a target
dApp, signing payloads, managing token approvals, checking balances, and
claiming testnet faucets.

The skill is **wallet-backend agnostic**. The `wallet-extension` tool exposes a
registry (`WALLET_BACKENDS = {"metamask", "rabby", "phantom", ...}`) and this
skill never imports a specific extension by name. The operator picks one in
`config/config.yaml.wallet.backend`; the rest is pluggable.

If `target_cfg.chain_family == "none"` (pure-web target), the entire skill is
skipped — no wallet, no RPC, no faucet.

## Capabilities

### Connection

- `ensure_connected()` — idempotent, returns True if already connected.
- `connect()` — drive the dApp's connect-modal → wallet-popup flow.
- `disconnect()` — disconnect cleanly.
- `switch_network(chain_ref)` — switch to the chain referenced by the target.

### Transactions

- `approve_transaction(safety_check=True)` — approve the popup currently open.
- `reject_transaction()` — reject a popup.
- `sign_message(msg)` — sign an arbitrary payload.
- `approve_token(token_address, spender, amount)` — ERC20 allowance.
- `run_chain_task(task)` — generic dispatch used by `task-completion`.

### Balance

- `get_native_balance()` — chain-native gas balance (ETH / SOL / ATOM / …).
- `get_token_balance(token_ref)` — ERC20 (or SPL/CW20) balance by reference.
- `get_all_balances()` — full snapshot.

### Faucet

- `claim_faucet(faucet_id)` — claim from one configured faucet.
- `claim_all_available()` — sweep every off-cooldown faucet.
- `check_faucet_cooldowns()` — return `{faucet_id: ready_at}`.

## Reference Implementation

```python
from datetime import datetime, timedelta, timezone
from decimal import Decimal

class WalletOperations:
    """Backend-agnostic driver. The injected extension's UI quirks are
    isolated behind `self.backend` (a WalletBackend instance)."""

    def __init__(self, browser, backend, rpc, faucets, config):
        self.browser  = browser
        self.backend  = backend            # WalletBackend (metamask/rabby/phantom/...)
        self.rpc      = rpc                # RpcClient
        self.faucets  = faucets            # FaucetRegistry
        self.config   = config
        self.connected = False
        self.address   = None
        self.network   = None

    # ----- connection --------------------------------------------------------

    async def ensure_connected(self) -> bool:
        if await self.backend.is_connected(self.browser.page):
            self.connected = True
            return True
        return await self.connect()

    async def connect(self) -> bool:
        try:
            await self.browser.safe_click(self.backend.dapp_connect_button)
            await self.browser.page.wait_for_timeout(2000)
            await self.browser.safe_click(self.backend.dapp_select_button)
            await self.backend.approve_connection(self.browser.context)
            await self.browser.page.wait_for_timeout(2000)
            self.address  = await self.backend.read_address(self.browser.page)
            self.connected = True
            return True
        except Exception:
            return False

    async def switch_network(self, chain_ref: str) -> bool:
        return await self.backend.switch_network(self.browser.context, chain_ref)

    # ----- transactions ------------------------------------------------------

    async def approve_transaction(self, safety_check: bool = True, timeout: int = 60) -> dict:
        popup = await self.backend.wait_for_popup(self.browser.context, timeout=timeout)
        if not popup:
            raise WalletApprovalError("popup_not_found")
        if safety_check:
            screenshot = await self.browser.screenshot("tx_approval")
            details    = await self.backend.read_tx_details(popup)
            if not self._tx_safe(details):
                await self.backend.reject(popup)
                raise WalletApprovalError(f"unsafe_tx:{details}")
        await self.backend.approve(popup)
        return {"status": "approved", "ts": datetime.now(timezone.utc).isoformat()}

    async def reject_transaction(self) -> bool:
        popup = await self.backend.wait_for_popup(self.browser.context, timeout=10)
        if not popup:
            return False
        return await self.backend.reject(popup)

    async def sign_message(self, message: str) -> str:
        popup = await self.backend.wait_for_popup(self.browser.context, timeout=20)
        if not popup:
            raise WalletApprovalError("popup_not_found")
        return await self.backend.sign_message(popup, message)

    async def approve_token(self, token_ref, spender, amount: int) -> dict:
        tx = await self.rpc.encode_erc20_approve(token_ref, spender, amount)
        return await self.run_chain_task({"kind": "raw_tx", "tx": tx})

    async def run_chain_task(self, task: dict) -> bool:
        kind = task.get("kind")
        if kind == "swap":     return await self._do_swap(task)
        if kind == "bridge":   return await self._do_bridge(task)
        if kind == "stake":    return await self._do_stake(task)
        if kind == "claim":    return await self._do_claim(task)
        if kind == "sign":     await self.sign_message(task.get("payload", "")); return True
        if kind == "raw_tx":   return await self._broadcast_raw(task["tx"])
        return False

    # ----- balances ----------------------------------------------------------

    async def get_native_balance(self) -> Decimal:
        return await self.rpc.get_native_balance(self.address)

    async def get_token_balance(self, token_ref: str) -> Decimal:
        return await self.rpc.get_token_balance(token_ref, self.address)

    async def get_all_balances(self) -> dict:
        snap = {"native": await self.get_native_balance(), "tokens": {}}
        for name, ref in (self.config.get("watched_tokens") or {}).items():
            snap["tokens"][name] = await self.get_token_balance(ref)
        return snap

    # ----- faucet ------------------------------------------------------------

    async def claim_faucet(self, faucet_id: str) -> bool:
        return await self.faucets.claim(faucet_id, address=self.address, browser=self.browser)

    async def claim_all_available(self) -> dict:
        results: dict[str, bool] = {}
        for f in await self.faucets.cooldowns_ready():
            results[f.id] = await self.claim_faucet(f.id)
        return results

    async def check_faucet_cooldowns(self) -> dict:
        return await self.faucets.cooldowns()

    # ----- safety ------------------------------------------------------------

    def _tx_safe(self, details: dict) -> bool:
        target_chain = self.config.get("target_chain_id")
        if target_chain and details.get("chain_id") and int(details["chain_id"]) != int(target_chain):
            return False
        if Decimal(str(details.get("value", 0))) > Decimal(str(self.config.get("max_tx_value", 10**18))):
            return False
        return True
```

## Wallet Backend Abstraction (sketch)

```python
class WalletBackend(Protocol):
    """Minimal contract every backend must satisfy."""
    name: str
    dapp_connect_button: str
    dapp_select_button:  str

    async def is_connected(self, page) -> bool: ...
    async def approve_connection(self, context) -> None: ...
    async def read_address(self, page) -> str: ...
    async def switch_network(self, context, chain_ref) -> bool: ...
    async def wait_for_popup(self, context, *, timeout) -> Any | None: ...
    async def read_tx_details(self, popup) -> dict: ...
    async def approve(self, popup) -> bool: ...
    async def reject(self, popup) -> bool: ...
    async def sign_message(self, popup, message) -> str: ...
```

Concrete implementations live in `src/tools/wallet_backends/` (MetaMask, Rabby,
Phantom). Adding a new backend = one module + entry in `WALLET_BACKENDS`.

## Gas Budget Management

```python
gas = await wallet.check_gas_budget()
if not gas["sufficient"]:
    await wallet.claim_all_available()
    gas = await wallet.check_gas_budget()
if not gas["sufficient"]:
    await communicator.alert("critical", "No gas, all faucets on cooldown.")
```

## Security Rules

1. **Never** log, persist, or transmit a raw private key. Keystores are
   v3-encrypted at rest (`wallet_security.encrypt_keystore`).
2. Screenshot tx details before every approval (audit trail).
3. Reject any tx whose `chain_id` doesn't match `target_chain_id`.
4. Reject any tx whose `value` exceeds `max_tx_value`.
5. Reject any token approval with `amount > max_token_approval_value`.
6. Faucet results must be verified by an RPC re-read of `get_native_balance`,
   not by trusting the UI.

## Multi-Chain Outlook

The runtime only ships an EVM RpcClient today. The skill itself is structured
so non-EVM backends (Solana/Cosmos/Bitcoin) can be plugged in by providing:

- a `WalletBackend` implementation for the matching extension,
- an `RpcClient` adapter exposing `get_native_balance`, `get_token_balance`,
  `encode_erc20_approve`-equivalents, and `broadcast_raw`,
- a faucet entry per chain.

Until those adapters exist, leave `chain_family` set to `evm` (or `none` for
pure-web targets).
