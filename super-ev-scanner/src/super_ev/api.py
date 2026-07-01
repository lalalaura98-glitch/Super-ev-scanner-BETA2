"""The Odds API v4 client.

Single networking layer for the whole project (replaces the four
separate request wrappers in the source repos). Supports a mock mode so
the scanners can be exercised with zero API credits / no network.
"""

from __future__ import annotations

from typing import Any

import requests

from .config import BASE_URL, Settings
from . import mock_data


class OddsApiError(RuntimeError):
    """Raised when an Odds API request fails."""


class OddsApiClient:
    def __init__(self, settings: Settings, *, timeout: int = 20):
        self.settings = settings
        self.timeout = timeout

    # -- low level -----------------------------------------------------
    def _get(self, path: str, params: dict[str, Any]) -> Any:
        try:
            api_key = self.settings.require_key()
        except RuntimeError as exc:
            # Missing key is a config problem, but surface it through the
            # project's own error type so callers handle it like any other
            # failed request instead of getting a raw traceback.
            raise OddsApiError(str(exc)) from exc
        params = {"apiKey": api_key, **params}
        url = f"{BASE_URL}{path}"
        try:
            resp = requests.get(url, params=params, timeout=self.timeout)
        except requests.RequestException as exc:
            # Network / proxy / DNS failures (e.g. blocked egress policy).
            raise OddsApiError(f"Network error calling {path}: {exc}") from exc

        remaining = resp.headers.get("x-requests-remaining")
        if remaining is not None:
            print(f"  [API requests remaining: {remaining}]")

        if resp.status_code >= 400:
            raise OddsApiError(
                f"Odds API HTTP {resp.status_code} for {path}: {resp.text[:300]}"
            )
        try:
            return resp.json()
        except ValueError as exc:
            raise OddsApiError("Odds API response was not valid JSON.") from exc

    # -- endpoints -----------------------------------------------------
    def get_odds(self, sport: str, markets: list[str]) -> list[dict[str, Any]]:
        """Game-line odds for a sport across all books in the region."""
        if self.settings.mock:
            return mock_data.mock_events(sport)
        return self._get(
            f"/sports/{sport}/odds",
            {
                "regions": self.settings.region,
                "markets": ",".join(markets),
                "oddsFormat": self.settings.odds_format,
                "dateFormat": "iso",
            },
        )

    def get_event_odds(self, sport: str, event_id: str, markets: list[str]) -> dict[str, Any]:
        """Per-event odds (used for player props; paid tiers only)."""
        if self.settings.mock:
            return mock_data.mock_prop_event(sport)
        return self._get(
            f"/sports/{sport}/events/{event_id}/odds",
            {
                "regions": self.settings.region,
                "markets": ",".join(markets),
                "oddsFormat": self.settings.odds_format,
                "dateFormat": "iso",
            },
        )
