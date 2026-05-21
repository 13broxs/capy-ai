"""CAPY Multi-Agent Framework — Main Entry Point.

Hermes-style architecture:
    Orchestrator → Scheduler → Agents → Tools → Memory

Usage:
    python main.py                # Normal mode
    python main.py --headless     # Production (no VNC debug)
    python main.py --dry-run      # Log actions without executing
"""

from __future__ import annotations

import asyncio
import signal
import sys
from pathlib import Path

# Ensure project root on path
sys.path.insert(0, str(Path(__file__).parent))

from src.agents import (
    WorkerAgent,
    StrategistAgent,
    CuratorAgent,
    WatcherAgent,
    CommunicatorAgent,
)
from src.llm.model_router import ModelRouter
from src.memory.sqlite import MemoryBackend
from src.orchestrator.core import CapyOrchestrator
from src.orchestrator.telegram_interface import TelegramInterface
from src.strategy.engine import StrategyEngine
from src.tools.browser import BrowserHarness
from src.tools.faucet import FaucetClaimer
from src.tools.notifier import TelegramNotifier
from src.tools.rpc import RpcClient
from src.tools.wallet_manager import WalletManager
from src.utils.config import load_config, load_env, load_schedule_config
from src.utils.logger import get_logger
from src.utils.targets import (
    ensure_valid_target_config,
    get_active_target_config,
    get_effective_schedule_config,
    has_target_capability,
)

log = get_logger("main")


async def main() -> None:
    """Initialize all components and run the CAPY system."""
    log.info("=" * 50)
    log.info("CAPY Multi-Agent Framework — Starting...")
    log.info("=" * 50)

    # Load environment + config.
    load_env()
    config = load_config()
    target = get_active_target_config(config)
    ensure_valid_target_config(target, config)

    chain_family = target.get("chain_family", "none")
    runtime_network = (
        target.get("network")
        or config.get("agent", {}).get("active_network", "")
    )
    schedule_config = get_effective_schedule_config(load_schedule_config(), target)

    log.info(
        "Active target: %s (%s, surface=%s, chain=%s, network=%s)",
        target.get("display_name", target.get("id")),
        target.get("target_type", "generic"),
        target.get("surface", "web-app"),
        chain_family,
        runtime_network or "n/a",
    )

    # --- Tools ---
    log.info("Initializing tools...")
    memory = MemoryBackend()
    await memory.connect()

    browser = BrowserHarness()
    await browser.launch()

    wallet_manager = WalletManager(browser.context)

    rpc = None
    faucet = None
    if chain_family == "evm" and runtime_network:
        rpc = RpcClient(network=runtime_network)
        faucet = FaucetClaimer(browser, network=runtime_network)

    notifier = TelegramNotifier()
    strategy = StrategyEngine(memory, config=config, target=target)

    # Shared tools dict — injected into every agent.
    tools = {
        "browser": browser,
        "memory": memory,
        "rpc": rpc,
        "faucet": faucet,
        "notifier": notifier,
        "strategy": strategy,
        "wallet_manager": wallet_manager,
    }

    # --- Model router + orchestrator ---
    router = ModelRouter()
    orch = CapyOrchestrator(router, schedule_config=schedule_config)

    # --- Agent registration (capability-gated) ---
    orch.register_agent(WatcherAgent(router, **tools))
    if has_target_capability(target, "workflow"):
        orch.register_agent(WorkerAgent(router, **tools))
    if has_target_capability(target, "decision"):
        orch.register_agent(StrategistAgent(router, **tools))
    if has_target_capability(target, "tasks"):
        orch.register_agent(CuratorAgent(router, **tools))
    if has_target_capability(target, "engagement"):
        orch.register_agent(CommunicatorAgent(router, **tools))

    # --- Operator interface ---
    tg = TelegramInterface(orch)

    # --- Start ---
    await orch.start()
    await tg.start()

    stop_event = asyncio.Event()

    def _signal_handler():
        log.info("Shutdown signal received")
        stop_event.set()

    loop = asyncio.get_running_loop()
    for sig in (signal.SIGINT, signal.SIGTERM):
        try:
            loop.add_signal_handler(sig, _signal_handler)
        except NotImplementedError:
            pass  # Windows

    log.info("CAPY running. Press Ctrl+C to stop.")

    try:
        await stop_event.wait()
    except KeyboardInterrupt:
        pass
    finally:
        log.info("Shutting down...")
        await tg.stop()
        await orch.shutdown()
        await memory.close()
        await notifier.close()
        log.info("Goodbye.")


if __name__ == "__main__":
    try:
        asyncio.run(main())
    except KeyboardInterrupt:
        pass
