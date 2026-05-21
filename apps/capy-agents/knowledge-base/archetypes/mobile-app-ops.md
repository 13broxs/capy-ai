---
archetype: mobile-app-ops
created: 2026-05-21
---

# Archetype: `mobile-app-ops`

## One-Sentence Definition

The reward surface lives **inside a mobile application** — Android / iOS
installs, app-store flows, deep-link handoffs to wallets/browsers, push-
notification driven engagement.

## Evidence Patterns

- App Store / Play Store / TestFlight links in marketing copy.
- "Install the app and reach level X" framing.
- Deep-link handoffs (mobile app ↔ wallet app, mobile app ↔ browser
  authentication).
- Device-binding language ("one account per device", "device fingerprint
  required").
- Push notifications driving daily engagement.

## Reward Signal

`f(install, login, daily_open, in_app_action_count)` → `mobile_reward`.
Some programmes reward installs (one-shot); most reward sustained daily
opens + in-app actions.

## Executor Blueprint

1. Map the **install / login / device-binding flow** before any executor
   work starts. Device binding is irreversible on most platforms.
2. Separate **app-native actions** (deterministic in-app flows) from
   **wallet/browser handoffs** (deep-link round-trips). Each requires its
   own automation harness.
3. CAPY does **not** ship a mobile harness today. For mobile targets, set
   `surface: mobile-app` in the target profile; the validator will skip
   browser-specific checks, and operators must wire their own ADB /
   Appium / Maestro driver.
4. Once a mobile harness is plugged in, the same `WorkerAgent /
   StrategistAgent / CuratorAgent / WatcherAgent` cycles drive it through
   the standard `target_cfg.activities` shape.

## Risks

- **Device fingerprinting** — Play Store / App Store can detect emulators
  and ban accounts.
- **Deep-link jumps** between app and wallet / browser are brittle. A
  failed handoff strands the agent.
- **Push-driven cadence** — missing the push window can forfeit the day's
  reward.
- **Update churn** — the app updates frequently and breaks selectors;
  budget for harness maintenance.

## Cheapest Validation Checks

- Document the **login and recovery** flow (recovery is harder than first
  login).
- Check whether **device binding** blocks account rotation — this matters
  for multi-target operators.

## Target Profile Hints

```yaml
surface: mobile-app
pages: {}                                       # browser pages not used
capabilities:
  workflow: false                                # disable browser workflow
  tasks: true                                    # mobile harness sweeps tasks
engagement:
  primary_channel: push
  required_daily: [open_app]
thresholds:
  reserve_pct_floor: 0.10
```

## Related Archetypes

- Often combined with `points-farming` (daily opens earn points) and
  `social-verification` (in-app social actions).
