"""Shared result dataclasses for all scanners."""

from __future__ import annotations

from dataclasses import dataclass, field, asdict
from typing import Any


@dataclass(frozen=True)
class OutcomePrice:
    """A single priced selection at a single bookmaker."""

    event_id: str
    event_name: str
    sport: str
    market: str
    selection: str
    bookmaker: str
    decimal_odds: float
    point: float | None = None


@dataclass(frozen=True)
class EVOpportunity:
    """A +EV bet: consensus true prob exceeds the target book's priced prob."""

    event_name: str
    sport: str
    market: str
    selection: str
    bookmaker: str
    point: float | None
    american_odds: float
    decimal_odds: float
    book_implied_prob: float   # vigged prob from the target book's price
    consensus_true_prob: float  # de-vigged consensus from other books
    edge_pct: float             # (consensus_true - book_implied) * 100
    ev_pct: float               # expected value as % of stake
    kelly_fraction: float
    n_consensus_books: int

    def as_dict(self) -> dict[str, Any]:
        return asdict(self)


@dataclass(frozen=True)
class ArbOpportunity:
    """A risk-free arbitrage across books (best price per outcome)."""

    event_name: str
    sport: str
    market: str
    implied_probability: float  # sum of 1/best_odds across outcomes
    profit_percent: float
    selections: list[OutcomePrice] = field(default_factory=list)

    def stake_plan(self, total_stake: float) -> list[dict[str, Any]]:
        """Split `total_stake` so every outcome returns the same payout."""
        stake = max(float(total_stake), 0.0)
        if stake <= 0 or self.implied_probability <= 0:
            return []
        plan = []
        for outcome in self.selections:
            amount = stake / (outcome.decimal_odds * self.implied_probability)
            plan.append({
                "selection": outcome.selection,
                "bookmaker": outcome.bookmaker,
                "decimal_odds": round(outcome.decimal_odds, 4),
                "stake": round(amount, 2),
                "payout": round(amount * outcome.decimal_odds, 2),
            })
        return plan

    def as_dict(self) -> dict[str, Any]:
        d = asdict(self)
        d["selections"] = [asdict(s) for s in self.selections]
        return d
