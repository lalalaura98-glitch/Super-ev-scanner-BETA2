"""
Odds math primitives shared by every scanner.

Consolidated from fanduel-ev-scanner, ev_sports_betting (utils.py),
arbitragefinder, and arbitrage-betting-scanner-bot — deduplicated into a
single, tested module. All conversions assume two-way (or normalized
multi-way) markets unless noted.
"""

from __future__ import annotations

from typing import Iterable


# ----------------------------------------------------------------------
# CONVERSIONS
# ----------------------------------------------------------------------

def american_to_decimal(odds: float) -> float:
    """American odds -> decimal (total return per $1 staked, incl. stake)."""
    if odds > 0:
        return odds / 100 + 1
    return 100 / -odds + 1


def decimal_to_american(decimal_odds: float) -> float:
    """Decimal odds -> American odds."""
    if decimal_odds <= 1:
        raise ValueError("decimal odds must be > 1")
    if decimal_odds >= 2:
        return (decimal_odds - 1) * 100
    return -100 / (decimal_odds - 1)


def american_to_implied_prob(odds: float) -> float:
    """American odds -> implied probability (vig included)."""
    if odds > 0:
        return 100 / (odds + 100)
    return -odds / (-odds + 100)


def decimal_to_implied_prob(decimal_odds: float) -> float:
    """Decimal odds -> implied probability (vig included)."""
    if decimal_odds <= 0:
        raise ValueError("decimal odds must be > 0")
    return 1 / decimal_odds


def to_decimal(price: float) -> float | None:
    """
    Best-effort coercion of an API price to decimal odds.

    Heuristic from arbitrage-betting-scanner-bot: integer-like magnitudes
    >= 100 are American; values > 1 are already decimal. Returns None for
    anything that cannot be a valid price.
    """
    if price is None:
        return None
    try:
        value = float(price)
    except (TypeError, ValueError):
        return None
    if value >= 100 and float(value).is_integer():
        return american_to_decimal(value)
    if value <= -100 and float(value).is_integer():
        return american_to_decimal(value)
    if value <= 1:
        return None
    return value


# ----------------------------------------------------------------------
# DE-VIG
# ----------------------------------------------------------------------

def devig_two_way(prob_a: float, prob_b: float) -> tuple[float | None, float | None]:
    """Normalize two implied probabilities so they sum to 1 (remove vig)."""
    total = prob_a + prob_b
    if total <= 0:
        return None, None
    return prob_a / total, prob_b / total


def devig_multiway(probs: Iterable[float]) -> list[float]:
    """Normalize N implied probabilities to sum to 1 (multiplicative method)."""
    probs = list(probs)
    total = sum(probs)
    if total <= 0:
        return []
    return [p / total for p in probs]


# ----------------------------------------------------------------------
# VALUE & STAKING
# ----------------------------------------------------------------------

def expected_value(true_prob: float, decimal_odds: float, stake: float = 1.0) -> float:
    """Expected profit on `stake` given a true win probability and the price."""
    win = stake * decimal_odds - stake
    return win * true_prob - (1 - true_prob) * stake


def ev_percent(true_prob: float, decimal_odds: float) -> float:
    """Expected value as a percentage of stake. +5.0 == +5% EV."""
    return (true_prob * decimal_odds - 1) * 100


def kelly_fraction(true_prob: float, decimal_odds: float) -> float:
    """
    Fraction of bankroll to stake by the Kelly criterion.

    b = decimal_odds - 1 (net fractional odds). Returns 0 for -EV bets
    rather than a negative stake.
    """
    b = decimal_odds - 1
    if b <= 0:
        return 0.0
    f = (true_prob * b - (1 - true_prob)) / b
    return max(f, 0.0)
