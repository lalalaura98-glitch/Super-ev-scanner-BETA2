"""Arbitrage scanner.

Adapted from arbitrage-betting-scanner-bot (the best-engineered of the
source repos) and unified onto The Odds API v4 schema. For each event it
takes the best price per outcome across all books; if the implied
probabilities sum to < 1 there is a risk-free arbitrage.

The outcome parser is intentionally tolerant of key variations so the
same code works on live Odds API data and on other providers' shapes.
"""

from __future__ import annotations

from typing import Any, Iterable

from .models import ArbOpportunity, OutcomePrice
from .oddsmath import to_decimal


def _first(d: dict[str, Any], *keys, default=""):
    for k in keys:
        if d.get(k):
            return d[k]
    return default


def _event_name(event: dict[str, Any]) -> str:
    home = _first(event, "home_team", "home")
    away = _first(event, "away_team", "away")
    if home and away:
        return f"{away} @ {home}"
    return str(_first(event, "name", "title", "id", default="Unknown event"))


def _iter_outcomes(event: dict[str, Any]) -> Iterable[OutcomePrice]:
    bookmakers = event.get("bookmakers") or event.get("sportsbooks") or []
    if not isinstance(bookmakers, list):
        return
    base = {
        "event_id": str(_first(event, "id", "event_id", "key")),
        "event_name": _event_name(event),
        "sport": str(_first(event, "sport_key", "sport")),
    }
    for bm in bookmakers:
        if not isinstance(bm, dict):
            continue
        book = str(_first(bm, "title", "name", "key", default="Unknown"))
        for market in bm.get("markets", []) or []:
            if not isinstance(market, dict):
                continue
            mkey = str(_first(market, "key", "market", default="h2h"))
            for outcome in market.get("outcomes", []) or []:
                if not isinstance(outcome, dict):
                    continue
                name = _first(outcome, "name", "selection", "team")
                price = to_decimal(_first(outcome, "price", "odds", "decimal_odds", default=None))
                if not name or price is None:
                    continue
                yield OutcomePrice(
                    market=mkey, selection=str(name), bookmaker=book,
                    decimal_odds=price, point=outcome.get("point"), **base,
                )


def find_arbitrage(
    events: Iterable[dict[str, Any]],
    *,
    market: str = "h2h",
    min_profit_percent: float = 0.0,
) -> list[ArbOpportunity]:
    market_filter = market.strip().lower()
    opportunities: list[ArbOpportunity] = []

    for event in events:
        best: dict[str, OutcomePrice] = {}
        for outcome in _iter_outcomes(event):
            if market_filter and outcome.market.strip().lower() != market_filter:
                continue
            key = " ".join(outcome.selection.lower().split())
            cur = best.get(key)
            if cur is None or outcome.decimal_odds > cur.decimal_odds:
                best[key] = outcome

        if len(best) < 2:
            continue
        selections = list(best.values())
        implied = sum(1 / s.decimal_odds for s in selections)
        if implied <= 0:
            continue
        profit = (1 / implied - 1) * 100
        if profit < min_profit_percent:
            continue
        first = selections[0]
        opportunities.append(ArbOpportunity(
            event_name=first.event_name,
            sport=first.sport,
            market=first.market,
            implied_probability=implied,
            profit_percent=round(profit, 4),
            selections=sorted(selections, key=lambda s: s.selection),
        ))

    opportunities.sort(key=lambda o: o.profit_percent, reverse=True)
    return opportunities
