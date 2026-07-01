"""Faithful The Odds API v4 sample payloads for offline runs and tests.

Shaped exactly like a real /v4/sports/{sport}/odds response so the
scanners run identically against mock and live data. Contains a known
+EV line and a known arbitrage so the demos always show output.
"""

from __future__ import annotations

from typing import Any


def _nba_event() -> dict[str, Any]:
    # FanDuel prices the Knicks at +110 (47.6%) while the sharp/other
    # books de-vig to ~52.7% true -> a clean +EV play on the Knicks.
    return {
        "id": "nba-evt-1",
        "sport_key": "basketball_nba",
        "commence_time": "2026-07-01T23:00:00Z",
        "home_team": "Boston Celtics",
        "away_team": "New York Knicks",
        "bookmakers": [
            {"key": "fanduel", "title": "FanDuel", "markets": [{"key": "h2h", "outcomes": [
                {"name": "Boston Celtics", "price": -130},
                {"name": "New York Knicks", "price": 110},
            ]}]},
            {"key": "draftkings", "title": "DraftKings", "markets": [{"key": "h2h", "outcomes": [
                {"name": "New York Knicks", "price": -120},
                {"name": "Boston Celtics", "price": 100},
            ]}]},
            {"key": "pinnacle", "title": "Pinnacle", "markets": [{"key": "h2h", "outcomes": [
                {"name": "Boston Celtics", "price": 102},
                {"name": "New York Knicks", "price": -122},
            ]}]},
        ],
    }


def _nfl_arb_event() -> dict[str, Any]:
    # Best price per side across books: Bills 2.10 (FD) + Chiefs 2.05 (DK)
    # -> implied sum 0.964 -> ~3.7% risk-free arbitrage.
    return {
        "id": "nfl-evt-1",
        "sport_key": "americanfootball_nfl",
        "commence_time": "2026-07-02T17:00:00Z",
        "home_team": "Kansas City Chiefs",
        "away_team": "Buffalo Bills",
        "bookmakers": [
            {"key": "fanduel", "title": "FanDuel", "markets": [{"key": "h2h", "outcomes": [
                {"name": "Buffalo Bills", "price": 110},
                {"name": "Kansas City Chiefs", "price": -125},
            ]}]},
            {"key": "draftkings", "title": "DraftKings", "markets": [{"key": "h2h", "outcomes": [
                {"name": "Buffalo Bills", "price": -133},
                {"name": "Kansas City Chiefs", "price": 105},
            ]}]},
        ],
    }


_BY_SPORT = {
    "basketball_nba": [_nba_event()],
    "americanfootball_nfl": [_nfl_arb_event()],
}


def mock_events(sport: str) -> list[dict[str, Any]]:
    return _BY_SPORT.get(sport, [])


def _prob_to_american(p: float) -> int:
    p = min(max(p, 0.02), 0.98)
    return round(-100 * p / (1 - p)) if p >= 0.5 else round(100 * (1 - p) / p)


def mock_prop_event(sport: str = "basketball_nba", n_players: int = 60) -> dict[str, Any]:
    """
    A realistic per-event player-props payload: one `player_points`
    market whose outcomes bundle every player's Over/Under across three
    books. FanDuel is priced generously (a real edge) on most players so
    the +EV scan surfaces a full ranked list. Deterministic.
    """
    fd, dk, pin = [], [], []
    for i in range(n_players):
        player = f"Player {i + 1:02d}"
        line = 15.5 + (i % 20)
        fair_over = 0.42 + ((i * 13) % 17) / 100.0  # 0.42 .. 0.58
        fair_under = 1 - fair_over
        edge = 0.02 + ((i * 7) % 7) / 100.0          # 0.02 .. 0.08 generosity

        def ou(over_imp, under_imp):
            return (
                {"name": "Over", "description": player, "point": line, "price": _prob_to_american(over_imp)},
                {"name": "Under", "description": player, "point": line, "price": _prob_to_american(under_imp)},
            )

        # Consensus books carry normal ~3% vig centered on the fair prob.
        for book in (dk, pin):
            o, u = ou(fair_over * 1.03, fair_under * 1.03)
            book.extend([o, u])
        # FanDuel underprices the Over by `edge` -> +EV on the Over.
        o, u = ou(fair_over - edge, fair_under * 1.05)
        fd.extend([o, u])

    def book(key, title, outcomes):
        return {"key": key, "title": title, "markets": [{"key": "player_points", "outcomes": outcomes}]}

    return {
        "id": "prop-evt-1",
        "sport_key": sport,
        "commence_time": "2026-07-01T23:00:00Z",
        "home_team": "Home Team",
        "away_team": "Away Team",
        "bookmakers": [
            book("fanduel", "FanDuel", fd),
            book("draftkings", "DraftKings", dk),
            book("pinnacle", "Pinnacle", pin),
        ],
    }
