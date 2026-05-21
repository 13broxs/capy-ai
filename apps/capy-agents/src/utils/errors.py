"""Structured error types for the CAPY multi-agent framework.

Replace bare `Exception` catches with these where domain semantics matter.
`CapyError` is the root for all framework errors. `PhantomError` is kept as
an alias for backwards-compatibility with any external import.
"""

from __future__ import annotations


class CapyError(Exception):
    """Base class for all CAPY-specific errors."""


# Alias retained so external integrations that imported `PhantomError`
# continue to work after the rename.
PhantomError = CapyError


# --- LLM ---

class LLMError(CapyError):
    """Generic LLM-side error (HTTP, network, bad response)."""


class ProviderUnavailable(LLMError):
    """The selected provider has no credentials configured."""


class BudgetExhausted(LLMError):
    """All models in the agent's fallback chain are over budget."""


# --- Wallet / Chain ---

class WalletError(CapyError):
    """Wallet operation failed (unlock, sign, network switch)."""


class RpcError(CapyError):
    """RPC call failed after all retries / fallback URLs."""


# --- Browser ---

class BrowserError(CapyError):
    """Browser harness failed (launch, navigation, selector miss)."""


class SelectorMiss(BrowserError):
    """A required selector did not appear in time."""


# --- Strategy ---

class StrategyError(CapyError):
    """Strategy decision could not be made (insufficient data, bad state)."""


# --- Configuration ---

class TargetConfigError(CapyError):
    """The active target profile is missing required values or is disabled."""
