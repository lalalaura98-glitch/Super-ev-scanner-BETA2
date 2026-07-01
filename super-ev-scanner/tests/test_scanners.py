from super_ev.arb_scanner import find_arbitrage
from super_ev.config import Settings
from super_ev.ev_scanner import scan_ev
from super_ev import mock_data


def _settings(**kw):
    s = Settings(api_key="test")
    for k, v in kw.items():
        setattr(s, k, v)
    return s


def test_ev_finds_knicks_value():
    events = mock_data.mock_events("basketball_nba")
    results = scan_ev(events, ["h2h"], _settings(min_edge_pct=1.0))
    assert len(results) == 1
    r = results[0]
    assert r.selection == "New York Knicks"
    assert r.bookmaker == "fanduel"
    assert r.consensus_true_prob > r.book_implied_prob  # the definition of +EV
    assert r.ev_pct > 0
    assert r.n_consensus_books == 2  # DK + Pinnacle, target book excluded


def test_ev_matches_by_name_not_index():
    # FanDuel and DraftKings list outcomes in opposite order in the
    # fixture; name-matching must still pick the Knicks consensus.
    events = mock_data.mock_events("basketball_nba")
    r = scan_ev(events, ["h2h"], _settings(min_edge_pct=1.0))[0]
    # ~52.4% true (avg of DK 52.2 + Pinnacle 52.6), not the 49% an
    # index-based mismatch would produce.
    assert 51.0 < r.consensus_true_prob < 54.0


def test_ev_threshold_filters():
    events = mock_data.mock_events("basketball_nba")
    assert scan_ev(events, ["h2h"], _settings(min_edge_pct=99.0)) == []


def test_arb_finds_nfl_opportunity():
    events = mock_data.mock_events("americanfootball_nfl")
    opps = find_arbitrage(events, market="h2h")
    assert len(opps) == 1
    o = opps[0]
    assert round(o.profit_percent, 1) == 3.7
    plan = o.stake_plan(100)
    assert abs(sum(leg["stake"] for leg in plan) - 100) < 0.05
    payouts = [leg["payout"] for leg in plan]
    assert max(payouts) - min(payouts) < 0.05  # equalized payout = true arb
