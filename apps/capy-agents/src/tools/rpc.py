"""RPC client — async Web3 for chain-bound EVM targets.

Multi-URL failover + exponential backoff retry. ERC-20 balance and
total supply are returned decimal-adjusted; raw uint256 variants are
exposed for callers that need them.

This file is EVM-only. Non-EVM targets should not rely on it; the
chain layer is intentionally pluggable.
"""

from __future__ import annotations

from typing import Any

from web3 import AsyncWeb3

from src.utils.config import load_config
from src.utils.errors import RpcError
from src.utils.logger import get_logger
from src.utils.retry import async_retry

log = get_logger("tools.rpc")


_ERC20_BALANCE_ABI = [
    {
        "inputs": [{"type": "address"}],
        "name": "balanceOf",
        "outputs": [{"type": "uint256"}],
        "stateMutability": "view",
        "type": "function",
    }
]
_ERC20_SUPPLY_ABI = [
    {
        "inputs": [],
        "name": "totalSupply",
        "outputs": [{"type": "uint256"}],
        "stateMutability": "view",
        "type": "function",
    }
]
_ERC20_DECIMALS_ABI = [
    {
        "inputs": [],
        "name": "decimals",
        "outputs": [{"type": "uint8"}],
        "stateMutability": "view",
        "type": "function",
    }
]


class RpcClient:
    """Async Web3 RPC client with URL fallback + retry."""

    def __init__(self, rpc_urls: list[str] | None = None,
                 network: str | None = None):
        cfg = load_config()
        selected = network or cfg.get("agent", {}).get(
            "active_network", "base-sepolia"
        )
        urls = rpc_urls or (
            cfg.get("networks", {}).get(selected, {}).get("rpc_urls", [])
            or ["https://sepolia.base.org"]
        )
        self.network = selected
        self._urls = list(urls)
        self._clients = [
            AsyncWeb3(AsyncWeb3.AsyncHTTPProvider(u)) for u in self._urls
        ]
        self._decimals_cache: dict[str, int] = {}

    # ---------- internal helpers ----------

    async def _call_with_failover(self, action_name: str, fn):
        """Run `fn(w3)` over each RPC client until one succeeds."""
        last_exc: Exception | None = None
        for url, w3 in zip(self._urls, self._clients):
            try:
                return await fn(w3)
            except Exception as e:  # noqa: BLE001 — propagated as RpcError
                last_exc = e
                log.warning("%s failed via %s: %s", action_name, url, e)
        raise RpcError(f"{action_name}: all RPC URLs failed: {last_exc}")

    # ---------- public API ----------

    async def is_connected(self) -> bool:
        async def _do(w3: AsyncWeb3) -> bool:
            return await w3.is_connected()

        try:
            return await self._call_with_failover("is_connected", _do)
        except RpcError:
            return False

    @async_retry(attempts=3, base_delay=0.5)
    async def get_eth_balance(self, address: str) -> float:
        async def _do(w3: AsyncWeb3) -> float:
            checksum = w3.to_checksum_address(address)
            balance = await w3.eth.get_balance(checksum)
            return float(w3.from_wei(balance, "ether"))

        try:
            return await self._call_with_failover("get_eth_balance", _do)
        except RpcError as e:
            log.error("Native balance error: %s", e)
            return 0.0

    # Alias for clarity in non-ETH chains.
    async def get_native_balance(self, address: str) -> float:
        return await self.get_eth_balance(address)

    @async_retry(attempts=3, base_delay=0.5)
    async def get_token_decimals(self, token: str) -> int:
        token_l = token.lower()
        if token_l in self._decimals_cache:
            return self._decimals_cache[token_l]

        async def _do(w3: AsyncWeb3) -> int:
            contract = w3.eth.contract(
                address=w3.to_checksum_address(token),
                abi=_ERC20_DECIMALS_ABI,
            )
            return int(await contract.functions.decimals().call())

        try:
            d = await self._call_with_failover("get_token_decimals", _do)
        except RpcError as e:
            log.warning("decimals() failed for %s, assuming 18: %s", token, e)
            d = 18
        self._decimals_cache[token_l] = d
        return d

    @async_retry(attempts=3, base_delay=0.5)
    async def get_token_balance_raw(self, token: str, holder: str) -> int:
        async def _do(w3: AsyncWeb3) -> int:
            contract = w3.eth.contract(
                address=w3.to_checksum_address(token),
                abi=_ERC20_BALANCE_ABI,
            )
            return int(
                await contract.functions.balanceOf(
                    w3.to_checksum_address(holder)
                ).call()
            )

        try:
            return await self._call_with_failover("get_token_balance", _do)
        except RpcError as e:
            log.error("Token balance error: %s", e)
            return 0

    async def get_token_balance(self, token: str, holder: str) -> float:
        raw = await self.get_token_balance_raw(token, holder)
        if raw == 0:
            return 0.0
        decimals = await self.get_token_decimals(token)
        return raw / (10 ** decimals)

    @async_retry(attempts=3, base_delay=0.5)
    async def get_total_supply_raw(self, token: str) -> int:
        async def _do(w3: AsyncWeb3) -> int:
            contract = w3.eth.contract(
                address=w3.to_checksum_address(token),
                abi=_ERC20_SUPPLY_ABI,
            )
            return int(await contract.functions.totalSupply().call())

        try:
            return await self._call_with_failover("get_total_supply", _do)
        except RpcError as e:
            log.error("Total supply error: %s", e)
            return 0

    async def get_total_supply(self, token: str) -> float:
        raw = await self.get_total_supply_raw(token)
        if raw == 0:
            return 0.0
        decimals = await self.get_token_decimals(token)
        return raw / (10 ** decimals)

    async def get_gas_price(self) -> float:
        async def _do(w3: AsyncWeb3) -> float:
            price = await w3.eth.gas_price
            return float(w3.from_wei(price, "gwei"))

        try:
            return await self._call_with_failover("get_gas_price", _do)
        except RpcError:
            return 0.0

    async def get_wallet_reserve_pct(self, token: str, holder: str) -> float:
        raw_bal = await self.get_token_balance_raw(token, holder)
        raw_sup = await self.get_total_supply_raw(token)
        if raw_sup == 0:
            return 0.0
        return raw_bal / raw_sup
