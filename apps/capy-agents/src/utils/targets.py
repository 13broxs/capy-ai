"""Helpers for loading and validating the active target profile.

CAPY is project-agnostic. Every concrete target (a website, a DeFi
protocol, a points campaign, a mobile app, an infrastructure service)
ships as a *profile* inside `config/config.yaml` under `targets.catalog`.

These helpers normalise the merged `targets.defaults + targets.catalog[id]`
view and expose typed lookups so the runtime never reads raw YAML deeply.
"""

from __future__ import annotations

from copy import deepcopy
from typing import Any

from src.utils.config import load_config
from src.utils.errors import TargetConfigError


# Canonical capability flags. Aliases preserve backward-compatibility with
# the older PvE/PvP/quests/social vocabulary so existing configs keep working.
CAPABILITY_ALIASES: dict[str, str] = {
    "pve": "workflow",
    "pvp": "decision",
    "quests": "tasks",
    "social": "engagement",
}

CANONICAL_CAPABILITIES: tuple[str, ...] = (
    "health",
    "workflow",
    "decision",
    "tasks",
    "engagement",
    "research",
)


def _merge_dicts(base: dict[str, Any], override: dict[str, Any]) -> dict[str, Any]:
    """Deep-merge two dicts, with override taking precedence."""
    merged = deepcopy(base)
    for key, value in override.items():
        if isinstance(value, dict) and isinstance(merged.get(key), dict):
            merged[key] = _merge_dicts(merged[key], value)
        else:
            merged[key] = deepcopy(value)
    return merged


def _legacy_game_to_target(game_id: str, game_cfg: dict[str, Any]) -> dict[str, Any]:
    """Adapt the legacy `games.*` schema into the new `targets.*` shape."""
    return {
        "display_name": game_cfg.get("display_name", game_id.replace("-", " ").title()),
        "capabilities": {
            "health": True,
            "workflow": bool(game_cfg.get("pve")),
            "decision": bool(game_cfg.get("pvp")),
            "tasks": bool(game_cfg.get("quests")),
            "engagement": bool(game_cfg.get("quests", {}).get("social_enabled")),
        },
        "pages": {"home": game_cfg.get("url", "")},
        "network": game_cfg.get("network"),
        "resource": {
            "token_address": game_cfg.get("token_address"),
            "agent_address": game_cfg.get("agent_address"),
            "balance_keys": ["resource_balance", "native_balance"],
            "symbol": game_cfg.get("symbol", "RESOURCE"),
        },
        "activities": {
            "workflow": game_cfg.get("pve", {}),
            "decision": game_cfg.get("pvp", {}),
            "tasks": game_cfg.get("quests", {}),
        },
    }


def _normalize_capabilities(capabilities: dict[str, Any]) -> dict[str, bool]:
    """Translate any alias keys to canonical capability names."""
    normalized: dict[str, bool] = {}
    for key, value in capabilities.items():
        canonical = CAPABILITY_ALIASES.get(key, key)
        normalized[canonical] = bool(value)
    return normalized


def _normalize_activities(activities: dict[str, Any]) -> dict[str, Any]:
    """Translate alias keys to canonical names inside the activities map."""
    normalized: dict[str, Any] = {}
    for key, value in activities.items():
        canonical = CAPABILITY_ALIASES.get(key, key)
        normalized[canonical] = deepcopy(value)
    return normalized


def _normalize_selectors(selectors: dict[str, Any]) -> dict[str, Any]:
    """Translate alias keys to canonical names inside the selectors map."""
    normalized: dict[str, Any] = {}
    for key, value in selectors.items():
        canonical = CAPABILITY_ALIASES.get(key, key)
        normalized[canonical] = deepcopy(value)
    return normalized


def get_active_target_config(cfg: dict[str, Any] | None = None) -> dict[str, Any]:
    """Return the merged active-target profile.

    Order of precedence: catalog entry > targets.defaults > legacy `games.*`.
    Capability and activity keys are normalised to canonical names.
    """
    cfg = cfg or load_config()
    agent_cfg = cfg.get("agent", {})
    active_target = agent_cfg.get("active_target") or agent_cfg.get("active_game")

    targets_cfg = cfg.get("targets", {})
    defaults = targets_cfg.get("defaults", {})
    catalog = targets_cfg.get("catalog", {})
    target_cfg = deepcopy(catalog.get(active_target, {}))

    if not target_cfg and active_target:
        legacy_game = cfg.get("games", {}).get(active_target)
        if legacy_game:
            target_cfg = _legacy_game_to_target(active_target, legacy_game)

    merged = _merge_dicts(defaults, target_cfg)
    merged.setdefault("id", active_target or "unconfigured")
    merged.setdefault("display_name", merged["id"].replace("-", " ").title())
    merged.setdefault("target_type", merged.get("kind", "generic"))
    merged.setdefault("chain_family", "none")
    merged.setdefault("surface", "web-app")
    merged.setdefault("capabilities", {})
    merged.setdefault("pages", {})
    merged.setdefault("selectors", {})
    merged.setdefault("activities", {})
    merged.setdefault("resource", {})
    merged.setdefault("engagement", merged.get("social", {}))

    merged["capabilities"] = _normalize_capabilities(merged["capabilities"])
    merged["activities"] = _normalize_activities(merged["activities"])
    merged["selectors"] = _normalize_selectors(merged["selectors"])
    return merged


def get_target_type(target_cfg: dict[str, Any]) -> str:
    return target_cfg.get("target_type") or target_cfg.get("kind", "generic")


def get_target_capabilities(target_cfg: dict[str, Any]) -> dict[str, bool]:
    capabilities = target_cfg.get("capabilities", {})
    return {
        CAPABILITY_ALIASES.get(key, key): bool(value)
        for key, value in capabilities.items()
    }


def has_target_capability(target_cfg: dict[str, Any], capability: str) -> bool:
    canonical = CAPABILITY_ALIASES.get(capability, capability)
    return get_target_capabilities(target_cfg).get(canonical, False)


def get_target_page(
    target_cfg: dict[str, Any],
    page_name: str,
    default: str = "",
) -> str:
    return target_cfg.get("pages", {}).get(page_name) or default


def get_target_home_url(target_cfg: dict[str, Any]) -> str:
    return (
        get_target_page(target_cfg, "home")
        or target_cfg.get("url", "")
        or ""
    )


def get_target_selector(
    target_cfg: dict[str, Any],
    *path: str,
    default: str = "",
) -> str:
    """Walk `selectors.*` following the given path. Returns default if any
    segment is missing or not a string.

    Capability aliases are honoured (e.g. `selectors.pve.entry` reads the
    same value as `selectors.workflow.entry`).
    """
    current: Any = target_cfg.get("selectors", {})
    for idx, segment in enumerate(path):
        if idx == 0:
            segment = CAPABILITY_ALIASES.get(segment, segment)
        if not isinstance(current, dict):
            return default
        current = current.get(segment)
    return current if isinstance(current, str) else default


def get_target_stat_names(target_cfg: dict[str, Any]) -> list[str]:
    """Names of opponent stats / counterparty metrics this target exposes."""
    activities = target_cfg.get("activities", {})
    decision_cfg = activities.get("decision") or activities.get("pvp", {})
    stat_names = decision_cfg.get("stat_names", []) if isinstance(decision_cfg, dict) else []
    return [str(name) for name in stat_names if name]


def get_target_flow_value(
    target_cfg: dict[str, Any],
    activity: str,
    key: str,
    default: Any = None,
) -> Any:
    """Read an activity-level scalar.

    Both legacy (`pve`, `pvp`, `quests`, `social`) and canonical
    (`workflow`, `decision`, `tasks`, `engagement`) names are accepted.
    """
    canonical = CAPABILITY_ALIASES.get(activity, activity)
    activities = target_cfg.get("activities", {})
    section = activities.get(canonical) or activities.get(activity) or {}
    if not isinstance(section, dict):
        return default
    return section.get(key, default)


def get_effective_schedule_config(
    base_schedule: dict[str, Any] | None,
    target_cfg: dict[str, Any],
) -> dict[str, Any]:
    return _merge_dicts(base_schedule or {}, target_cfg.get("schedule", {}))


def get_resource_balance(
    state: dict[str, Any] | None,
    target_cfg: dict[str, Any],
    default: float = 0.0,
) -> float:
    """Read a target-specific resource balance from a state snapshot.

    Honours the per-target `resource.balance_keys` allow-list with sensible
    fallbacks for projects that historically used `micro_balance` or
    `game_token_balance`.
    """
    if not state:
        return default

    resource_cfg = target_cfg.get("resource", {})
    balance_keys = resource_cfg.get("balance_keys") or [
        resource_cfg.get("balance_key"),
        "resource_balance",
        "native_balance",
        "game_token_balance",
        "micro_balance",
    ]

    for key in balance_keys:
        if key and state.get(key) is not None:
            return float(state[key])
    return default


def get_target_workflow_variants(target_cfg: dict[str, Any]) -> dict[str, dict[str, Any]]:
    """Return the named workflow variants registered under this target.

    Replaces the old `activities.pve.zones` lookup. Each variant typically
    declares `cost`, `expected_reward`, optional `min_balance_multiple`,
    `tier`, or any other operator-defined metric.
    """
    activities = target_cfg.get("activities", {})
    workflow_cfg = activities.get("workflow") or activities.get("pve", {})
    if not isinstance(workflow_cfg, dict):
        return {}
    variants = workflow_cfg.get("variants") or workflow_cfg.get("zones") or {}
    if not isinstance(variants, dict):
        return {}
    return variants


def get_target_decision_counters(target_cfg: dict[str, Any]) -> dict[str, str]:
    """Return the optional counterparty → counter-pick map for decisions."""
    activities = target_cfg.get("activities", {})
    decision_cfg = activities.get("decision") or activities.get("pvp", {})
    if not isinstance(decision_cfg, dict):
        return {}
    counters = decision_cfg.get("counter_map") or decision_cfg.get("counters") or {}
    if not isinstance(counters, dict):
        return {}
    return {str(k): str(v) for k, v in counters.items()}


def validate_target_config(
    target_cfg: dict[str, Any],
    cfg: dict[str, Any] | None = None,
) -> list[str]:
    """Return a list of validation errors. Empty list means the target is runnable."""
    cfg = cfg or load_config()
    errors: list[str] = []

    if not target_cfg.get("id") or target_cfg.get("id") == "unconfigured":
        errors.append("No active target is configured.")

    if not target_cfg.get("enabled", False):
        errors.append("Active target is disabled. Set `enabled: true` on a real target profile.")

    chain_family = target_cfg.get("chain_family", "none")
    surface = target_cfg.get("surface", "web-app")

    # Chain-aware targets require a known network.
    if chain_family not in {"none", "evm", "solana", "cosmos", "bitcoin"}:
        errors.append(
            f"Unsupported chain family `{chain_family}`. Currently supported: "
            f"none | evm | solana | cosmos | bitcoin."
        )
    if chain_family != "none":
        network = target_cfg.get("network") or cfg.get("agent", {}).get("active_network")
        if not network:
            errors.append("Chain-aware target has no network configured.")
        elif network not in cfg.get("networks", {}):
            errors.append(f"Target network `{network}` is missing from `networks` config.")

    home_url = get_target_home_url(target_cfg)
    capabilities = get_target_capabilities(target_cfg)

    if capabilities.get("workflow"):
        if not home_url and surface != "mobile-app":
            errors.append("Workflow-enabled target requires `pages.home` (web/mixed surfaces).")
        if not get_target_workflow_variants(target_cfg):
            errors.append("Workflow-enabled target requires at least one variant under "
                          "`activities.workflow.variants`.")
        if surface != "mobile-app" and not get_target_selector(target_cfg, "workflow", "entry"):
            errors.append("Workflow-enabled target requires `selectors.workflow.entry`.")

    if capabilities.get("decision"):
        if not home_url and surface != "mobile-app":
            errors.append("Decision-enabled target requires `pages.home` (web/mixed surfaces).")
        if surface != "mobile-app":
            for sel in ("entry", "queue", "result_screen"):
                if not get_target_selector(target_cfg, "decision", sel):
                    errors.append(f"Decision-enabled target requires `selectors.decision.{sel}`.")
        if not get_target_stat_names(target_cfg):
            errors.append("Decision-enabled target requires at least one configured "
                          "`activities.decision.stat_names` entry.")

    if capabilities.get("tasks"):
        if surface != "mobile-app":
            if not (get_target_page(target_cfg, "tasks")
                    or get_target_page(target_cfg, "quests")
                    or home_url):
                errors.append("Tasks-enabled target requires `pages.tasks` or `pages.home`.")
            if not get_target_selector(target_cfg, "tasks", "item"):
                errors.append("Tasks-enabled target requires `selectors.tasks.item`.")
            if not get_target_selector(target_cfg, "tasks", "claim"):
                errors.append("Tasks-enabled target requires `selectors.tasks.claim`.")

    if capabilities.get("engagement"):
        engagement_cfg = target_cfg.get("engagement", {}) or target_cfg.get("social", {})
        handle = (engagement_cfg.get("handle") or "").strip("@")
        if not handle:
            errors.append("Engagement-enabled target requires `engagement.handle`.")

    return errors


def ensure_valid_target_config(
    target_cfg: dict[str, Any],
    cfg: dict[str, Any] | None = None,
) -> None:
    """Raise TargetConfigError if the active target profile is not runnable."""
    errors = validate_target_config(target_cfg, cfg)
    if errors:
        raise TargetConfigError("Invalid active target profile:\n- " + "\n- ".join(errors))
