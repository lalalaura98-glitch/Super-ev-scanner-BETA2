"""Configuration: API access, book lists, sports, and tunables.

Reads from environment (optionally a .env file). Nothing here makes
network calls — it just centralizes the knobs the old projects each had
scattered in their own config modules.
"""

from __future__ import annotations

import os
from dataclasses import dataclass, field

try:  # optional convenience, mirrors arbitragefinder / mlb-positive-ev
    from dotenv import load_dotenv

    load_dotenv()
except Exception:  # pragma: no cover - dotenv is optional
    pass


# The Odds API v4 — the single provider every module standardizes on.
BASE_URL = "https://api.the-odds-api.com/v4"

# Sharp / low-vig books give the best "true probability" estimate.
# (Union of the sharp lists across ev_sports_betting and sports-ev-bot.)
SHARP_BOOKS = ["pinnacle", "betonlineag", "lowvig", "circasports"]

# Soft books are where +EV prices tend to appear.
SOFT_BOOKS = [
    "fanduel", "draftkings", "betmgm", "caesars",
    "pointsbetus", "betrivers", "espnbet", "fanatics",
]

DEFAULT_SPORTS = [
    "americanfootball_nfl",
    "basketball_nba",
    "baseball_mlb",
    "icehockey_nhl",
]

DEFAULT_MARKETS = ["h2h", "spreads", "totals"]


@dataclass
class Settings:
    api_key: str = field(default_factory=lambda: os.environ.get("ODDS_API_KEY", ""))
    region: str = field(default_factory=lambda: os.environ.get("ODDS_API_REGION", "us"))
    odds_format: str = "american"
    target_book: str = field(default_factory=lambda: os.environ.get("TARGET_BOOK", "fanduel"))
    # Books used to build the fair-value consensus for +EV scanning.
    consensus_books: list[str] = field(default_factory=lambda: SHARP_BOOKS + SOFT_BOOKS)
    min_edge_pct: float = 2.0       # +EV threshold (probability points)
    min_arb_profit_pct: float = 0.0  # arbitrage threshold (%)
    mock: bool = field(default_factory=lambda: os.environ.get("SUPER_EV_MOCK") == "1")

    def require_key(self) -> str:
        if not self.api_key and not self.mock:
            raise RuntimeError(
                "ODDS_API_KEY is not set. Export it, put it in a .env file, "
                "or run with --mock for offline sample data."
            )
        return self.api_key
