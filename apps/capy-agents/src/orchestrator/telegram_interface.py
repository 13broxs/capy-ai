"""Telegram operator interface for the CAPY framework."""

from __future__ import annotations

import asyncio
import os

import httpx

from src.orchestrator.core import CapyOrchestrator
from src.utils.logger import get_logger

log = get_logger("orchestrator.telegram")


class TelegramInterface:
    """Minimal Telegram bot exposing operator commands.

    Commands (all canonical names; legacy aliases also accepted):
        /status            — system status + LLM budget
        /workflow | /pve   — run a workflow cycle now
        /decision | /pvp   — run a decision cycle now
        /tasks    | /quest — run a task sweep now
        /engagement|/social — run an engagement cycle now
        /report            — send daily report
        /pause | /resume   — pause / resume scheduler
        /help              — list commands
    """

    def __init__(self, orch: CapyOrchestrator):
        self._orch = orch
        self._token = os.environ.get("TELEGRAM_BOT_TOKEN", "")
        self._chat_id = os.environ.get("TELEGRAM_CHAT_ID", "")
        self._client = httpx.AsyncClient(timeout=30)
        self._offset = 0
        self._running = False
        self._poll_task: asyncio.Task | None = None

    @property
    def api(self) -> str:
        return f"https://api.telegram.org/bot{self._token}"

    async def start(self) -> None:
        if not self._token:
            log.warning("No TELEGRAM_BOT_TOKEN — Telegram interface disabled")
            return
        self._running = True
        self._poll_task = asyncio.create_task(self._poll_loop())
        log.info("Telegram interface started")

    async def stop(self) -> None:
        self._running = False
        if self._poll_task:
            self._poll_task.cancel()
            try:
                await self._poll_task
            except (asyncio.CancelledError, Exception):
                pass
        await self._client.aclose()

    async def _poll_loop(self) -> None:
        """Long-poll for Telegram updates."""
        while self._running:
            try:
                resp = await self._client.get(
                    f"{self.api}/getUpdates",
                    params={"offset": self._offset, "timeout": 30},
                )
                data = resp.json()
                for update in data.get("result", []):
                    self._offset = update["update_id"] + 1
                    msg = update.get("message", {})
                    text = msg.get("text", "")
                    chat_id = str(msg.get("chat", {}).get("id", ""))

                    if chat_id != self._chat_id:
                        continue

                    response = await self._handle_command(text)
                    if response:
                        await self._send(chat_id, response)

            except asyncio.CancelledError:
                raise
            except Exception as e:
                log.error("Telegram poll error: %s", e)
                await asyncio.sleep(5)

    async def _handle_command(self, text: str) -> str | None:
        """Parse operator command. Accepts both canonical and legacy aliases."""
        cmd = text.strip().lower()

        if cmd == "/status":
            return await self._orch.get_status()
        if cmd in {"/workflow", "/pve", "/grind", "/work"}:
            return await self._orch.trigger_workflow()
        if cmd in {"/decision", "/pvp", "/fight"}:
            return await self._orch.trigger_decision()
        if cmd in {"/tasks", "/task", "/quest", "/quests"}:
            return await self._orch.trigger_tasks()
        if cmd in {"/engagement", "/engage", "/social"}:
            return await self._orch.trigger_engagement()
        if cmd == "/report":
            return await self._orch.trigger_report()
        if cmd == "/pause":
            self._orch.pause()
            return "⏸ CAPY paused"
        if cmd == "/resume":
            self._orch.resume()
            return "▶️ CAPY resumed"
        if cmd == "/help":
            return (
                "🤖 *CAPY Commands*\n"
                "/status — System status + LLM budget\n"
                "/workflow — Trigger a workflow cycle\n"
                "/decision — Trigger a decision cycle\n"
                "/tasks — Sweep claimable tasks\n"
                "/engagement — Run engagement actions\n"
                "/report — Send daily report\n"
                "/pause — Pause scheduler\n"
                "/resume — Resume scheduler\n"
                "/help — This message"
            )
        return None

    async def _send(self, chat_id: str, text: str) -> None:
        try:
            await self._client.post(
                f"{self.api}/sendMessage",
                json={"chat_id": chat_id, "text": text, "parse_mode": "Markdown"},
            )
        except Exception as e:
            log.error("Telegram send failed: %s", e)
