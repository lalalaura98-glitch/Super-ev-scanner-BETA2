from super_ev import mock_data
from super_ev.config import SHARP_BOOKS, SOFT_BOOKS
from super_ev.props import scan_props


CONSENSUS = SHARP_BOOKS + SOFT_BOOKS


def test_scan_props_groups_by_player_and_finds_ev():
    event = mock_data.mock_prop_event("basketball_nba", n_players=30)
    rows = scan_props([event], "fanduel", CONSENSUS, min_edge_pct=2.0, limit=None)
    assert rows, "should surface +EV props from a multi-player market"
    # every flagged prop is genuinely +EV vs the consensus
    assert all(r["consensus_true_prob"] > r["book_implied_prob"] for r in rows)
    assert all(r["ev_pct"] > 0 for r in rows)
    # one row per (player, side) — names are distinct players, not "Over"
    assert all(r["player"].startswith("Player") for r in rows)


def test_scan_props_respects_limit_and_ranking():
    event = mock_data.mock_prop_event("basketball_nba", n_players=60)
    rows = scan_props([event], "fanduel", CONSENSUS, min_edge_pct=1.0, limit=10)
    assert len(rows) <= 10
    evs = [r["ev_pct"] for r in rows]
    assert evs == sorted(evs, reverse=True)  # best first
