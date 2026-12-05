"""
AI model prices, USD per 1 million tokens: a setting ([prices] in limits.toml; own values in data/limits.toml),
never fixed in code (Step 11, Karthi's rule "every price is a setting"). A change applies at once, no restart.
Company-server and local models cost $0 per token (still counted: calls, tokens, time).
Models not listed are counted at the highest known price, so a budget is never under-counted.
"""

from __future__ import annotations

from limits import PRICE_KINDS, LimitsStore

_store: LimitsStore | None = None


def table(store: LimitsStore | None = None) -> dict[str, dict[str, float]]:
    """The prices in use: {model: {in, audio_in, cached, out}}."""
    global _store
    if store is None:
        if _store is None:
            _store = LimitsStore()
        store = _store
    return store.get().prices


def highest(prices: dict[str, dict[str, float]] | None = None) -> dict[str, float]:
    """The highest known price of each kind (for a model that is not listed)."""
    prices = prices if prices is not None else table()
    return {k: max(p[k] for p in prices.values()) for k in PRICE_KINDS}


def price_for(model: str | None, prices: dict[str, dict[str, float]] | None = None) -> dict | None:
    """Exact model id, else the longest known prefix (e.g. 'gemini-3.1-flash-lite-preview')."""
    if not model:
        return None
    prices = prices if prices is not None else table()
    if model in prices:
        return prices[model]
    hits = [k for k in prices if model.startswith(k)]
    return prices[max(hits, key=len)] if hits else None


def cost_usd(event: dict, worst_case: bool = False,
             prices: dict[str, dict[str, float]] | None = None) -> float | None:
    """Cost of one logged call (keys: model, in, out, think, cached, audio_in).
    Unknown model: None, or the worst-case estimate if worst_case=True. Failed calls (status != 200) cost 0."""
    if event.get("status", 200) != 200:
        return 0.0
    prices = prices if prices is not None else table()
    p = price_for(event.get("model"), prices) or (highest(prices) if worst_case else None)
    if not p:
        return None
    audio = event.get("audio_in", 0) or 0
    cached = event.get("cached", 0) or 0
    text_in = max(0, (event.get("in", 0) or 0) - audio - cached)
    out = (event.get("out", 0) or 0) + (event.get("think", 0) or 0)
    return (text_in * p["in"] + audio * p["audio_in"] + cached * p["cached"] + out * p["out"]) / 1_000_000
