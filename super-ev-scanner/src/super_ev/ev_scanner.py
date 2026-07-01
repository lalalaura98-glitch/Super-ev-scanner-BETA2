"""+EV game-line scanner.

The mathematically-correct version of the original fanduel-ev-scanner:
estimate each selection's true probability from the de-vigged consensus
of the OTHER books, then compare it to the probability implied by the
TARGET book's actual (vig-included) price. A bet is +EV when the
consensus true probability exceeds the target book's implied price.

Outcomes are matched across books by name AND point (so "Over 45.5" is
never compared to "Over 47", and outcome ordering is irrelevant).
"""

from __future__ import annotations

from typing import Any, Iterable

from .config import Settings
from .models import EVOpportunity
from .oddsmath import (
    american_to_decimal,
    american_to_implied_prob,
    devig_two_way,
    ev_percent,
    kelly_fraction,
)


def _book_market(game: dict[str, Any], book_key: str, market_key: str):
    for bm in game.get("bookmakers", []):
        if bm.get("key") == book_key:
            for market in bm.get("markets", []):
                if market.get("key") == market_key:
                    return market.get("outcomes")
    return None


def _outcome_key(outcome: dict[str, Any]) -> tuple[str, Any]:
    return (outcome.get("name"), outcome.get("point"))


def _devigged_by_key(outcomes) -> dict[tuple[str, Any], float]:
    """De-vig a clean two-way market -> {(name, point): true_prob}."""
    if not outcomes or len(outcomes) != 2:
        return {}
    pa = american_to_implied_prob(outcomes[0]["price"])
    pb = american_to_implied_prob(outcomes[1]["price"])
    ta, tb = devig_two_way(pa, pb)
    if ta is None:
        return {}
    return {_outcome_key(outcomes[0]): ta, _outcome_key(outcomes[1]): tb}


def analyze_game(game: dict[str, Any], market_key: str, settings: Settings) -> list[EVOpportunity]:
    target = settings.target_book
    target_outcomes = _book_market(game, target, market_key)
    if not target_outcomes or len(target_outcomes) != 2:
        return []  # two-way markets only in this version

    # Build consensus from every consensus book EXCEPT the target book.
    consensus: dict[tuple[str, Any], list[float]] = {}
    for book in settings.consensus_books:
        if book == target:
            continue
        for key, prob in _devigged_by_key(_book_market(game, book, market_key)).items():
            consensus.setdefault(key, []).append(prob)

    if not consensus:
        return []

    event_name = f"{game.get('away_team')} @ {game.get('home_team')}"
    sport = game.get("sport_key", "")
    out: list[EVOpportunity] = []

    for outcome in target_outcomes:
        samples = consensus.get(_outcome_key(outcome))
        if not samples:
            continue
        true_prob = sum(samples) / len(samples)
        american = outcome["price"]
        decimal = american_to_decimal(american)
        implied = american_to_implied_prob(american)
        edge = (true_prob - implied) * 100
        if edge < settings.min_edge_pct:
            continue
        point = outcome.get("point")
        name = outcome["name"]
        out.append(EVOpportunity(
            event_name=event_name,
            sport=sport,
            market=market_key,
            selection=f"{name} {point:+g}" if point is not None else name,
            bookmaker=target,
            point=point,
            american_odds=american,
            decimal_odds=round(decimal, 4),
            book_implied_prob=round(implied * 100, 2),
            consensus_true_prob=round(true_prob * 100, 2),
            edge_pct=round(edge, 2),
            ev_pct=round(ev_percent(true_prob, decimal), 2),
            kelly_fraction=round(kelly_fraction(true_prob, decimal), 4),
            n_consensus_books=len(samples),
        ))
    return out


def scan_ev(events: Iterable[dict[str, Any]], markets: list[str], settings: Settings) -> list[EVOpportunity]:
    results: list[EVOpportunity] = []
    for game in events:
        for market_key in markets:
            results.extend(analyze_game(game, market_key, settings))
    results.sort(key=lambda r: r.ev_pct, reverse=True)
    return results
