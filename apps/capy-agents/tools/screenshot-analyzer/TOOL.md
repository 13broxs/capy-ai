---
name: screenshot-analyzer
version: 1.1.0
type: vision-api
language: python
dependencies: [anthropic, pillow]
---

# Screenshot Analyzer Tool

## Overview

Vision-API fallback for the browser harness. When DOM selectors miss
(post-deploy UI change, new modal, unknown screen), the agent screenshots the
viewport and asks a multimodal LLM what the screen contains. The tool is
generic: it accepts a screenshot path + a prompt and returns either free-text
or a structured dict.

The provider is configurable — Claude Vision is the default because of latency
+ accuracy, but anything with multimodal support (OpenAI gpt-4o-vision,
Gemini, OpenRouter) plugs in through the same surface.

## Use Cases (domain-neutral)

1. **Unknown UI state** — DOM parse failed, need ground truth.
2. **Modal / alert detection** — captcha, rate-limit notice, maintenance page.
3. **Numeric extraction** when the DOM hides values behind canvas / images.
4. **Form layout discovery** when bootstrapping a new target profile.
5. **Visual signal extraction** for `target-research` (read leaderboard /
   reward page when the data is presented as an image).

The previous iteration listed "boss HP / opponent stats / gear stats" — those
were micro.fun-specific. They have been removed; analyzers should describe
*whatever* the screenshot shows, not anticipate a vertical.

## API

```python
import anthropic
import base64
import json
from pathlib import Path

class ScreenshotAnalyzer:
    def __init__(self, *, provider: str, api_key: str, model: str):
        self.provider = provider              # "anthropic" | "openai" | "openrouter" | ...
        self.model    = model
        self.client   = _make_client(provider, api_key)

    async def analyze(self, screenshot_path: str, question: str) -> str:
        """Free-text answer about a screenshot."""
        return await self._invoke(screenshot_path, question)

    async def extract_state(self, screenshot_path: str, schema: dict | None = None) -> dict:
        """Structured extraction. `schema` is a dict the LLM is told to fill;
        if omitted, falls back to a generic 'describe the page' schema."""
        prompt = self._build_extraction_prompt(schema or DEFAULT_SCHEMA)
        raw    = await self._invoke(screenshot_path, prompt)
        try:
            return json.loads(raw)
        except json.JSONDecodeError:
            return {"raw": raw, "parsed": False}


DEFAULT_SCHEMA = {
    "screen":       "string — name / title of the current screen",
    "primary_cta":  "string — main action button visible",
    "secondary_cta":"string — secondary action button visible",
    "fields":       "dict — visible numeric/text fields keyed by their label",
    "alerts":       "list  — any modal, banner, error text on screen",
    "next_action":  "string — what a user would most likely do next",
}
```

Operators wanting a vertical-specific schema (rank table, reward page,
governance proposal) pass a custom `schema` dict at call site — it's not
baked into the tool.

## Provider Routing

```python
def _make_client(provider, api_key):
    if provider == "anthropic": return anthropic.Anthropic(api_key=api_key)
    if provider == "openai":    return OpenAIClient(api_key=api_key)
    if provider == "openrouter":return OpenRouterClient(api_key=api_key)
    if provider == "gemini":    return GeminiClient(api_key=api_key)
    raise CapyError.ProviderUnavailable(provider)
```

The provider list mirrors `src/llm/providers.py` so the operator's existing
API keys work without re-configuration.

## Budget Management

```yaml
vision_api:
  provider: anthropic
  model: claude-sonnet-4-5-20251001
  max_calls_per_day: 50
  max_calls_per_hour: 10
  daily_budget_usd: 0.50          # ModelRouter enforces this
```

`ModelRouter.budget_tracker` accumulates spend; calls beyond the cap fall
through to the configured fallback provider, then to DOM-only mode (skipping
the vision step) before they fail loudly.

## When to Use Vision vs DOM

| Situation                       | Method                                  |
|---------------------------------|------------------------------------------|
| Known UI element                | DOM selector (free, fast)                |
| Unknown / changed UI            | Vision API                               |
| Captcha / modal interrupts flow | Vision API → alert via communicator      |
| Numeric inside canvas / image   | Vision API                               |
| Bootstrapping new target        | Vision API (build a selector map)        |
| Simple text extraction          | DOM selector                             |
| Error diagnosis                 | Vision API                               |

## Fallback Chain

```
1. Try DOM selector → if found, use it (free, fast).
2. If not found → screenshot + analyze() (cost, slower).
3. If Vision returns low-confidence → alert via communicator.
4. If budget exhausted → ModelRouter rotates provider; on second exhaustion
   the cycle is logged as `skipped:no_vision` and continues without it.
```

## Off-Limits

- No project-specific prompts hardcoded in source.
- No vertical-specific schema keys (no `vit/str/agi/int`, no `boss_hp`).
- Custom schemas are operator-supplied per call site.
