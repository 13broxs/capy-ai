"""x3-style debug payload generator (SUPERAGENT integration).

Builds a structured snapshot when an unrecoverable error happens so a
human (or an LLM in debug mode) can reason about it: recent operations,
last errors, current resource state, latest screenshot. Compact on
purpose — fits in a Telegram message + context window.
"""

from __future__ import annotations

import json
from datetime import datetime
from pathlib import Path
from typing import Any

from src.utils.config import DATA_DIR
from src.utils.time import utc_now


SCREENSHOTS_DIR = DATA_DIR / "screenshots"


async def build_debug_payload(memory, *, recent_actions: int = 5) -> dict[str, Any]:
    """Snapshot the system state for debugging."""
    recent: list[dict] = []
    recent_errors: list[dict] = []
    resource_state: dict | None = None

    try:
        recent = await memory.get_recent_operations(limit=recent_actions)
    except Exception:
        try:
            recent = await memory.get_recent_matches(limit=recent_actions)
        except Exception:
            pass

    try:
        recent_errors = await memory.get_recent_errors(hours=24)
    except Exception:
        pass

    try:
        resource_state = await memory.get_latest_resource_state()
    except Exception:
        try:
            resource_state = await memory.get_latest_wallet_state()
        except Exception:
            pass

    last_screenshot: str | None = None
    if SCREENSHOTS_DIR.exists():
        shots = sorted(
            SCREENSHOTS_DIR.glob("*.png"),
            key=lambda p: p.stat().st_mtime,
            reverse=True,
        )
        if shots:
            last_screenshot = str(shots[0])

    return {
        "timestamp": utc_now().isoformat(),
        "recent_actions": recent,
        "recent_errors": recent_errors[:5],
        "resource_state": resource_state,
        "wallet_state": resource_state,   # legacy alias
        "last_screenshot": last_screenshot,
    }


def format_payload_for_alert(payload: dict[str, Any]) -> str:
    """Render the payload as a compact Telegram-friendly Markdown block."""
    resource = payload.get("resource_state") or payload.get("wallet_state") or {}
    errs = payload.get("recent_errors") or []
    actions = payload.get("recent_actions") or []

    native = float(resource.get("native_balance") or resource.get("eth_balance", 0) or 0)
    reserve = float(resource.get("reserve_pct") or 0)

    lines = ["🛠 *CAPY Debug Payload*"]
    lines.append(f"ts: `{payload.get('timestamp')}`")
    lines.append(f"native: {native:.4f} | reserve: {reserve:.1%}")
    if errs:
        lines.append(f"errors (24h): {len(errs)}")
        for e in errs[:3]:
            msg = (e.get("message") or "")[:80]
            lines.append(f"  · {e.get('error_type', '?')}: {msg}")
    if actions:
        lines.append(f"recent: {len(actions)}")
        for a in actions[:3]:
            op_type = a.get("operation_type") or a.get("match_type") or "?"
            outcome = a.get("outcome") or a.get("result") or "?"
            context = a.get("context") or a.get("zone") or "-"
            lines.append(f"  · {op_type}/{outcome} ctx={context}")
    shot = payload.get("last_screenshot")
    if shot:
        lines.append(f"screenshot: `{Path(shot).name}`")
    return "\n".join(lines)


def dump_payload_json(payload: dict[str, Any]) -> str:
    return json.dumps(payload, indent=2, default=str)
