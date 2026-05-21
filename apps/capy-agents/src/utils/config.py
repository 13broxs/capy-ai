"""Config loader for the CAPY framework.

Three YAML inputs live under `config/`:
- `config.yaml`     → runtime, target catalog, thresholds, security limits
- `agents.yaml`     → per-role model assignment + fallback chain
- `schedule.yaml`   → cycle cadence (intervals / cron)

`.env` is loaded via python-dotenv; secret keys never live in YAML.
"""

from __future__ import annotations

import os
from pathlib import Path
from typing import Any

import yaml
from dotenv import load_dotenv

# --- Path Constants ---

PROJECT_ROOT = Path(__file__).parent.parent.parent
CONFIG_DIR = PROJECT_ROOT / "config"
DATA_DIR = PROJECT_ROOT / "data"
WIKI_DIR = PROJECT_ROOT / "wiki"
DOCS_DIR = PROJECT_ROOT / "docs"

# Ensure dirs exist
DATA_DIR.mkdir(exist_ok=True)
WIKI_DIR.mkdir(exist_ok=True)


def load_config(path: str | Path | None = None) -> dict[str, Any]:
    """Load main `config.yaml`."""
    config_path = Path(path) if path else CONFIG_DIR / "config.yaml"
    if config_path.exists():
        with open(config_path) as f:
            return yaml.safe_load(f) or {}
    return {}


def load_agents_config(path: str | Path | None = None) -> dict[str, Any]:
    """Load `agents.yaml` (per-role model assignment + fallback chain)."""
    config_path = Path(path) if path else CONFIG_DIR / "agents.yaml"
    if config_path.exists():
        with open(config_path) as f:
            return yaml.safe_load(f) or {}
    return _default_agents_config()


def load_schedule_config(path: str | Path | None = None) -> dict[str, Any]:
    """Load `schedule.yaml` (cycle cadence)."""
    config_path = Path(path) if path else CONFIG_DIR / "schedule.yaml"
    if config_path.exists():
        with open(config_path) as f:
            return yaml.safe_load(f) or {}
    # Fall back to schedule section in main config.
    main = load_config()
    return main.get("schedule", _default_schedule_config())


def load_env(path: str | Path | None = None) -> None:
    """Load `.env`."""
    env_path = Path(path) if path else CONFIG_DIR / ".env"
    if env_path.exists():
        load_dotenv(env_path)


def get(key: str, default: Any = None) -> Any:
    """Get config value with dot-notation support, falling back to env."""
    # Try env first.
    env_val = os.environ.get(key.upper().replace(".", "_"))
    if env_val is not None:
        return env_val

    # Try config.
    cfg = load_config()
    parts = key.split(".")
    current = cfg
    for part in parts:
        if isinstance(current, dict):
            current = current.get(part)
        else:
            return default
        if current is None:
            return default
    return current


# --- Defaults ---

def _default_agents_config() -> dict[str, Any]:
    """Default agent → model mapping.

    Roles align with `AgentName` enum. Model IDs use the provider-prefixed
    convention dispatched by `src.llm.providers`.
    """
    return {
        "models": {
            "sonnet": {
                "id": "anthropic/claude-sonnet-4-5",
                "limits": {"per_month": 5000},
            },
            "haiku": {
                "id": "anthropic/claude-haiku-4-5",
                "limits": {"per_month": 20000},
            },
            "glm": {
                "id": "openrouter/zhipuai/glm-4.5-air",
                "limits": {"per_month": 10000},
            },
        },
        "agents": {
            "orchestrator": {"model": "sonnet", "fallback": ["haiku", "glm"]},
            "worker": {"model": "haiku", "fallback": ["glm"]},
            "strategist": {"model": "sonnet", "fallback": ["haiku"]},
            "curator": {"model": "haiku", "fallback": ["glm"]},
            "watcher": {"model": "haiku", "fallback": ["glm"]},
            "communicator": {"model": "haiku", "fallback": ["glm"]},
            "researcher": {"model": "sonnet", "fallback": ["haiku", "glm"]},
        },
    }


def _default_schedule_config() -> dict[str, Any]:
    """Default schedule."""
    return {
        "cycles": {
            "health": {"interval_minutes": 30},
            "workflow": {"interval_hours": 4},
            "tasks": {"interval_hours": 6},
            "decision": {"times_utc": ["08:00", "20:00"]},
            "engagement": {"interval_hours": 8},
            "report": {"daily_digest": "0 0 * * *"},
            "meta_review": {"schedule": "0 0 * * 0"},
        },
    }
