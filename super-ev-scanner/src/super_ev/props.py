"""Player-props +EV scanner.

A real prop market from The Odds API bundles EVERY player's Over/Under
into one market (dozens of outcomes), so this module:

  1. groups a market's outcomes by player (the `description` field),
  2. de-vigs each OTHER book's Over/Under for that player+line,
  3. averages them into a consensus true probability, and
  4. compares it to the TARGET book's raw (vig-included) price.

That mirrors the game-line EV method: a prop is +EV when the consensus
true probability exceeds the price the target book is actually offering.
(De-vigging a single book against itself can never reveal EV.)

The XGBoost/LightGBM projection layer from sports-ev-bot is left as the
`project_stat` extension point.
"""

from __future__ import annotations

from typing import Any, Callable, Iterable

from .oddsmath import (
    american_to_decimal,
    american_to_implied_prob,
    devig_two_way,
    ev_percent,
    kelly_fraction,
)

# Empirically-derived win% shift per point of line difference, by stat.
# Carried over from sports-ev-bot's PropsAnalyzer.LINE_ADJUSTMENT_FACTORS.
LINE_ADJUSTMENT_FACTORS = {
    "player_points": 0.035, "player_rebounds": 0.040, "player_assists": 0.045,
    "player_threes": 0.055, "player_steals": 0.060, "player_blocks": 0.060,
    "player_points_rebounds_assists": 0.025, "DEFAULT": 0.035,
}


def project_stat(player: str, market: str) -> float | None:
    """Extension point for an ML projection (sports-ev-bot's AI scanner)."""
    return None


def adjust_for_line(true_prob: float, line_diff: float, market: str, side: str) -> float:
    """Shift a true probability for an alternate platform's different line."""
    factor = LINE_ADJUSTMENT_FACTORS.get(market, LINE_ADJUSTMENT_FACTORS["DEFAULT"])
    direction = -1 if side.lower() == "over" else 1
    return max(0.0, min(1.0, true_prob + direction * line_diff * factor))


def _by_player(outcomes: list[dict[str, Any]]) -> dict[str, dict[str, dict[str, Any]]]:
    """Group a market's outcomes -> {player: {"over": outcome, "under": outcome}}."""
    grouped: dict[str, dict[str, dict[str, Any]]] = {}
    for o in outcomes:
        player = o.get("description") or o.get("participant") or o.get("name")
        side = str(o.get("name", "")).lower()
        if side not in ("over", "under"):
            continue
        grouped.setdefault(player, {})[side] = o
    return grouped


def _book_true_probs(outcomes: list[dict[str, Any]]) -> dict[tuple, float]:
    """De-vig each player's Over/Under -> {(player, point, side): true_prob}."""
    out: dict[tuple, float] = {}
    for player, sides in _by_player(outcomes).items():
        over, under = sides.get("over"), sides.get("under")
        if not over or not under:
            continue
        t_over, t_under = devig_two_way(
            american_to_implied_prob(over["price"]),
            american_to_implied_prob(under["price"]),
        )
        if t_over is None:
            continue
        point = over.get("point")
        out[(player, point, "Over")] = t_over
        out[(player, point, "Under")] = t_under
    return out


def scan_event_props(event: dict[str, Any], target_book: str, consensus_books: Iterable[str],
                     min_edge_pct: float = 2.0) -> list[dict[str, Any]]:
    """Return +EV prop rows for one event (target book vs consensus)."""
    markets_target: dict[str, list[dict[str, Any]]] = {}
    consensus: dict[str, dict[tuple, list[float]]] = {}

    for bm in event.get("bookmakers", []):
        key = bm.get("key")
        for market in bm.get("markets", []):
            mkey = market.get("key", "")
            outcomes = market.get("outcomes", [])
            if key == target_book:
                markets_target[mkey] = outcomes
            elif key in consensus_books:
                bucket = consensus.setdefault(mkey, {})
                for ck, prob in _book_true_probs(outcomes).items():
                    bucket.setdefault(ck, []).append(prob)

    event_name = f"{event.get('away_team')} @ {event.get('home_team')}"
    rows: list[dict[str, Any]] = []

    for mkey, outcomes in markets_target.items():
        market_consensus = consensus.get(mkey, {})
        for player, sides in _by_player(outcomes).items():
            for side_label in ("Over", "Under"):
                o = sides.get(side_label.lower())
                if not o:
                    continue
                point = o.get("point")
                samples = market_consensus.get((player, point, side_label))
                if not samples:
                    continue
                true_prob = sum(samples) / len(samples)
                price = o["price"]
                implied = american_to_implied_prob(price)
                edge = (true_prob - implied) * 100
                if edge < min_edge_pct:
                    continue
                decimal = american_to_decimal(price)
                rows.append({
                    "event_name": event_name,
                    "market": mkey,
                    "player": player,
                    "side": side_label,
                    "line": point,
                    "american_odds": price,
                    "selection": f"{player} {side_label} {point}",
                    "book_implied_prob": round(implied * 100, 2),
                    "consensus_true_prob": round(true_prob * 100, 2),
                    "edge_pct": round(edge, 2),
                    "ev_pct": round(ev_percent(true_prob, decimal), 2),
                    "kelly_fraction": round(kelly_fraction(true_prob, decimal), 4),
                    "n_consensus_books": len(samples),
                })
    return rows


def scan_props(events: Iterable[dict[str, Any]], target_book: str, consensus_books: Iterable[str],
               *, min_edge_pct: float = 2.0, limit: int | None = 50) -> list[dict[str, Any]]:
    """Scan many events' props, ranked best-to-worst, capped at `limit`."""
    rows: list[dict[str, Any]] = []
    for event in events:
        rows.extend(scan_event_props(event, target_book, list(consensus_books), min_edge_pct))
    rows.sort(key=lambda r: r["ev_pct"], reverse=True)
    return rows if not limit else rows[:limit]
