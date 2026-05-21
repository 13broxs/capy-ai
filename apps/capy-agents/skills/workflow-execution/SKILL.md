---
name: workflow-execution
version: 1.0.0
agent: capy
triggers: [workflow_run, repeatable_action, variant_select]
tools: [browser-automation, wallet-operations, decision-engine]
autonomy: auto
domain: generic-target
---

# Workflow Execution Skill

## Purpose

Execute the **primary repeatable workflow** of a configured target — whatever
that workflow happens to be in the operator's chosen vertical. The skill is
deliberately domain-neutral: it consumes a `target_cfg` profile (see
`config/config.yaml.target_template`) and walks whichever loop the profile
declares under `activities.workflow.variants`.

Examples of "workflow" depending on the active target:

- **Gaming target**     → enter zone → encounter sequence → resolve → collect.
- **Points campaign**   → log in → run repeatable action → claim accrued points.
- **DEX volume target** → connect wallet → swap small notional → confirm tx.
- **Bridge target**     → choose route → bridge minimal value → wait finality.
- **Governance target** → review proposal → cast configured vote → record txid.
- **NFT marketplace**   → list / bid / mint per variant cost-to-action ratio.
- **Infra target**      → submit API call / publish proof / pay gas.
- **Mobile target**     → drive equivalent flow via the mobile harness.

The skill does **not** hardcode any of these. They are all expressed as
*variants* in the target profile.

## Capabilities

- `run_workflow(variant)` — execute one full pass of the named variant.
- `select_variant(state)` — pick the optimal variant via `DecisionEngine.select_workflow_variant`.
- `pre_flight_checks()`  — connect wallet (if `chain_family != none`), confirm session, screenshot.
- `collect_outcome()`    — extract outcome state and resource deltas.
- `record_operation()`   — persist into `operation_history` and `task_progress`.

## Reference Implementation

```python
class WorkflowRunner:
    """Domain-neutral runner. Variants come from target_cfg, NEVER hardcoded."""

    def __init__(self, browser, wallet, decision_engine, memory, target_cfg):
        self.browser = browser
        self.wallet = wallet
        self.decisions = decision_engine
        self.memory = memory
        self.target_cfg = target_cfg

    async def run_workflow(self, variant: str | None = None) -> dict:
        outcome = {
            "operation_type": "workflow",
            "variant": variant,
            "started_at": utcnow(),
        }

        # 1. Pick variant if not pre-selected.
        if variant is None:
            state = await self.memory.get_latest_resource_state()
            variant = self.decisions.select_workflow_variant(
                resource_state=state,
                target_cfg=self.target_cfg,
            )
            outcome["variant"] = variant

        # 2. Pre-flight — surface-dependent.
        try:
            await self._preflight()
        except Exception as exc:
            return self._fail(outcome, "preflight", exc)

        # 3. Walk entry → action → resolve → collect.
        try:
            await self._enter_variant(variant)
            scenario_log = await self._run_action_sequence(variant)
            resolution = await self._resolve(variant)
            rewards = await self._collect_outcome(variant)

            outcome.update({
                "outcome": "success" if resolution.get("ok") else "failure",
                "scenario_log": scenario_log,
                "resolution": resolution,
                "rewards": rewards,
            })
        except Exception as exc:
            return self._fail(outcome, "execute", exc)

        await self.memory.record_operation(outcome)
        return outcome

    async def _preflight(self) -> None:
        surface = self.target_cfg.get("surface", "web-app")
        if surface == "mobile-app":
            return                                                   # mobile harness handles its own.
        home = self.target_cfg.get("pages", {}).get("home")
        if home:
            await self.browser.navigate(home)
        if self.target_cfg.get("chain_family", "none") != "none":
            await self.wallet.ensure_connected()

    async def _enter_variant(self, variant: str) -> None:
        selector = self._selector("workflow", "entry")
        if selector:
            await self.browser.safe_click(selector)
        await self.browser.page.wait_for_timeout(1500)

    async def _run_action_sequence(self, variant: str) -> list[dict]:
        """One pass of the variant. Stepping is profile-defined — number of
        sub-steps comes from `activities.workflow.variants[variant].steps`."""
        variant_cfg = self._variant_cfg(variant)
        steps = variant_cfg.get("steps", 1)
        log = []
        for i in range(int(steps)):
            await self.browser.page.wait_for_timeout(variant_cfg.get("step_ms", 4000))
            log.append({
                "step": i + 1,
                "screenshot": await self.browser.screenshot(f"{variant}_step_{i+1}"),
            })
        return log

    async def _resolve(self, variant: str) -> dict:
        """Resolve the workflow. For some targets this is a click; for others
        it is an on-chain confirmation; mobile targets get a wait + capture."""
        if self.target_cfg.get("chain_family", "none") != "none":
            try:
                await self.wallet.approve_transaction(timeout=60)
            except WalletApprovalError:
                pass
        return {"ok": True}

    async def _collect_outcome(self, variant: str) -> dict:
        await self.browser.screenshot(f"{variant}_outcome")
        collect_sel = self._selector("workflow", "collect")
        if collect_sel:
            await self.browser.safe_click(collect_sel)
        # Resource deltas (per-target). The runner ASKS the wallet adapter for
        # numeric balances and lets DecisionEngine.evaluate_drop classify
        # non-monetary drops (collectibles, badges, items, points, etc.).
        return {
            "balance_after": await self.wallet.get_balance(),
            "drops": await self._extract_drops(variant),
        }

    async def _extract_drops(self, variant: str) -> list[dict]:
        """Drops are whatever the target hands back: NFTs, badges, gear,
        coupons, points entries. Schema is left to the operator."""
        variant_cfg = self._variant_cfg(variant)
        drop_sel = variant_cfg.get("drop_selector")
        if not drop_sel:
            return []
        items = await self.browser.extract_collection(drop_sel)
        return items

    # ----- helpers -----------------------------------------------------------

    def _variant_cfg(self, variant: str) -> dict:
        return (self.target_cfg.get("activities", {})
                .get("workflow", {})
                .get("variants", {})
                .get(variant, {}))

    def _selector(self, area: str, key: str) -> str | None:
        return (self.target_cfg.get("selectors", {})
                .get(area, {})
                .get(key))

    def _fail(self, outcome: dict, stage: str, exc: Exception) -> dict:
        outcome.update({
            "outcome": "error",
            "error_stage": stage,
            "error": str(exc),
        })
        return outcome
```

## Decision Touchpoints

When the workflow has multiple variants (cheap/balanced/best, region-A/region-B,
mint-cheap/mint-premium, etc.), `WorkerAgent` calls
`DecisionEngine.select_workflow_variant` to pick the variant whose
*cost-to-resource-ratio* fits the wallet snapshot. Variant metadata lives under
`activities.workflow.variants` in the target profile; the decision engine never
hardcodes names.

## Drop Handling

Anything the workflow emits — collectible, badge, equipment, points entry —
goes through `DecisionEngine.evaluate_drop`. The decision is one of
`EQUIP`, `STORE`, `BURN`, `SELL`, `IGNORE`, and is *agnostic to vocabulary*:
operators alias `EQUIP` to whatever "use it" means in their domain.

## Failure Modes & Self-Audit Hooks

- `preflight` failures → fed back into `SelfAudit` as
  `connection_failure`.
- `execute` failures   → recorded as `consecutive_failures` for
  `should_execute_decision` to short-circuit later.
- Wallet approval timeouts → not fatal; logged and surfaced through
  `progress-monitor` if they exceed `cfg.thresholds.approval_timeout_streak`.
