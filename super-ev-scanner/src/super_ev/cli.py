"""Unified command-line interface.

    python -m super_ev ev   --sport basketball_nba --markets h2h
    python -m super_ev arb  --sport americanfootball_nfl --market h2h
    python -m super_ev props --sport basketball_nba --event <id>

Add --mock to run against bundled sample data (no key, no network).
"""

from __future__ import annotations

import argparse
import sys

from .api import OddsApiClient, OddsApiError
from .arb_scanner import find_arbitrage
from .config import DEFAULT_MARKETS, DEFAULT_SPORTS, Settings
from .ev_scanner import scan_ev
from .props import scan_props
from .store import save_csv, save_json

DEFAULT_LIMIT = 50


def _limit_n(args) -> int | None:
    """0 (or negative) means 'no cap / show all'."""
    n = getattr(args, "limit", DEFAULT_LIMIT)
    return None if n is not None and n <= 0 else n


def _limit(results, args):
    n = _limit_n(args)
    return results if n is None else results[:n]


def _client(args) -> tuple[OddsApiClient, Settings]:
    settings = Settings()
    if args.mock:
        settings.mock = True
    if getattr(args, "region", None):
        settings.region = args.region
    if getattr(args, "target_book", None):
        settings.target_book = args.target_book
    # Fail fast (once) on a missing key rather than repeating the error for
    # every sport in the scan loop.
    if not settings.mock and not settings.api_key:
        raise OddsApiError(
            "ODDS_API_KEY is not set. Export it, put it in a .env file, "
            "or run with --mock for offline sample data."
        )
    return OddsApiClient(settings), settings


def _sports(args) -> list[str]:
    return [args.sport] if args.sport else DEFAULT_SPORTS


def _save(results, args, *, kind: str = "ev") -> None:
    if getattr(args, "save_json", None):
        print(f"  saved JSON  -> {save_json(results, args.save_json)}")
    if getattr(args, "save_csv", None):
        print(f"  saved CSV   -> {save_csv(results, args.save_csv)}")
    if getattr(args, "save_chart", None):
        try:
            from .viz import chart_from_arb, chart_from_ev, chart_from_props
        except ImportError:
            print("  chart skipped: install the viz extra  (pip install matplotlib)")
            return
        render = {"arb": chart_from_arb, "props": chart_from_props}.get(kind, chart_from_ev)
        print(f"  saved CHART -> {render(results, args.save_chart)}")


def cmd_ev(args) -> int:
    client, settings = _client(args)
    settings.min_edge_pct = args.min_edge
    markets = args.markets.split(",") if args.markets else DEFAULT_MARKETS
    all_results = []
    for sport in _sports(args):
        try:
            events = client.get_odds(sport, markets)
        except OddsApiError as exc:
            print(f"  {sport}: {exc}")
            continue
        all_results.extend(scan_ev(events, markets, settings))
    all_results.sort(key=lambda r: r.ev_pct, reverse=True)
    all_results = _limit(all_results, args)

    if not all_results:
        print("No +EV opportunities above threshold.")
        return 0
    print(f"\n{'='*70}\nTOP {len(all_results)} +EV OPPORTUNITIES (book: {settings.target_book})\n{'='*70}")
    for r in all_results:
        odds = f"+{r.american_odds}" if r.american_odds > 0 else str(r.american_odds)
        print(f"\n{r.event_name}  [{r.market}]")
        print(f"  Bet: {r.selection} @ {r.bookmaker} ({odds})")
        print(f"  implied {r.book_implied_prob}%  |  consensus {r.consensus_true_prob}% "
              f"({r.n_consensus_books} books)  |  edge {r.edge_pct}pp  |  "
              f"EV {r.ev_pct}%  |  Kelly {r.kelly_fraction}")
    _save(all_results, args, kind="ev")
    return 0


def cmd_arb(args) -> int:
    client, settings = _client(args)
    all_results = []
    for sport in _sports(args):
        try:
            events = client.get_odds(sport, [args.market])
        except OddsApiError as exc:
            print(f"  {sport}: {exc}")
            continue
        all_results.extend(find_arbitrage(events, market=args.market, min_profit_percent=args.min_profit))
    all_results.sort(key=lambda o: o.profit_percent, reverse=True)
    all_results = _limit(all_results, args)

    if not all_results:
        print("No arbitrage opportunities above threshold.")
        return 0
    print(f"\n{'='*70}\nTOP {len(all_results)} ARBITRAGE OPPORTUNITIES\n{'='*70}")
    for o in all_results:
        print(f"\n{o.event_name}  [{o.market}]  profit {o.profit_percent}%")
        for leg in o.stake_plan(args.stake):
            print(f"  {leg['selection']:<24} {leg['decimal_odds']} @ {leg['bookmaker']:<14} "
                  f"stake ${leg['stake']} -> ${leg['payout']}")
    _save(all_results, args, kind="arb")
    return 0


def _prop_events(client, settings, args, markets):
    """Collect per-event prop payloads for one event or a whole sport."""
    if args.event:
        return [client.get_event_odds(args.sport, args.event, markets)]
    if settings.mock:
        return [client.get_event_odds(args.sport, "mock", markets)]
    # Live: discover event ids from the game-line endpoint, then pull
    # props per event (each call costs credits — capped by --max-events).
    events = client.get_odds(args.sport, ["h2h"])
    ids = [e.get("id") for e in events if e.get("id")][: args.max_events]
    out = []
    for eid in ids:
        try:
            out.append(client.get_event_odds(args.sport, eid, markets))
        except OddsApiError as exc:
            print(f"  {eid}: {exc}")
    return out


def cmd_props(args) -> int:
    client, settings = _client(args)
    settings.min_edge_pct = args.min_edge
    markets = args.markets.split(",")
    try:
        events = _prop_events(client, settings, args, markets)
    except OddsApiError as exc:
        print(f"  {exc}")
        return 1
    rows = scan_props(events, settings.target_book, settings.consensus_books,
                      min_edge_pct=args.min_edge, limit=_limit_n(args))
    if not rows:
        print("No +EV props found (live props need a paid Odds API tier).")
        return 0
    print(f"\n{'='*70}\nTOP {len(rows)} +EV PLAYER PROPS (book: {settings.target_book})\n{'='*70}")
    for r in rows:
        odds = f"+{r['american_odds']}" if r["american_odds"] > 0 else str(r["american_odds"])
        print(f"  {r['player']:<14} {r['market']} {r['side']} {r['line']} @ {odds:<6}"
              f"  consensus {r['consensus_true_prob']}%  edge {r['edge_pct']}pp  EV {r['ev_pct']}%")
    _save(rows, args, kind="props")
    return 0


def cmd_report(args) -> int:
    """Build a multi-page PDF: top-N +EV props and top-N arbitrage."""
    # viz imports matplotlib lazily (inside its functions), so the failure
    # only surfaces when we actually build the PDF — guard that call below.
    from .viz import build_pdf_report
    from .viz import _props_section, _arb_section  # section builders

    client, settings = _client(args)
    settings.min_edge_pct = args.min_edge

    # +EV props
    prop_rows = scan_props(
        _prop_events(client, settings, args, args.markets.split(",")),
        settings.target_book, settings.consensus_books,
        min_edge_pct=args.min_edge, limit=args.props_limit,
    )
    # Arbitrage
    arbs = []
    for sport in _sports(args):
        try:
            arbs.extend(find_arbitrage(client.get_odds(sport, ["h2h"]), market="h2h"))
        except OddsApiError as exc:
            print(f"  {sport}: {exc}")
    arbs.sort(key=lambda o: o.profit_percent, reverse=True)
    arbs = arbs[: args.arb_limit]

    sections = [
        _props_section(prop_rows, f"Top {len(prop_rows)} +EV Player Props"),
        _arb_section(arbs, f"Top {len(arbs)} Arbitrage Opportunities"),
    ]
    try:
        out = build_pdf_report(sections, args.out)
    except ImportError:
        print("  report skipped: install the viz extra  (pip install matplotlib)")
        return 1
    print(f"  saved PDF report -> {out}  ({len(prop_rows)} props, {len(arbs)} arbs)")
    return 0


def build_parser() -> argparse.ArgumentParser:
    p = argparse.ArgumentParser(prog="super_ev", description="Unified +EV / arbitrage / props scanner.")
    p.add_argument("--mock", action="store_true", help="Use bundled sample data (no key/network).")
    p.add_argument("--region", default=None, help="us | uk | eu | au")
    p.add_argument("--target-book", default=None, help="Book to evaluate (default: fanduel)")
    sub = p.add_subparsers(dest="command", required=True)

    chart_help = "image path for the color-coded value chart (.png or .pdf)"

    ev = sub.add_parser("ev", help="Scan game lines for +EV vs consensus.")
    ev.add_argument("--sport", default=None)
    ev.add_argument("--markets", default=None, help="comma list: h2h,spreads,totals")
    ev.add_argument("--min-edge", type=float, default=2.0)
    ev.add_argument("--limit", type=int, default=DEFAULT_LIMIT, help="max results (0 = all)")
    ev.add_argument("--save-json", default=None)
    ev.add_argument("--save-csv", default=None)
    ev.add_argument("--save-chart", default=None, help=chart_help)
    ev.set_defaults(func=cmd_ev)

    arb = sub.add_parser("arb", help="Scan for risk-free arbitrage.")
    arb.add_argument("--sport", default=None)
    arb.add_argument("--market", default="h2h")
    arb.add_argument("--min-profit", type=float, default=0.0)
    arb.add_argument("--stake", type=float, default=100.0)
    arb.add_argument("--limit", type=int, default=DEFAULT_LIMIT, help="max results (0 = all)")
    arb.add_argument("--save-json", default=None)
    arb.add_argument("--save-csv", default=None)
    arb.add_argument("--save-chart", default=None, help=chart_help)
    arb.set_defaults(func=cmd_arb)

    props = sub.add_parser("props", help="Scan player props for +EV vs consensus.")
    props.add_argument("--sport", required=True)
    props.add_argument("--event", default=None, help="single event id (omit to scan the sport)")
    props.add_argument("--markets", default="player_points", help="comma list of prop markets")
    props.add_argument("--min-edge", type=float, default=2.0)
    props.add_argument("--limit", type=int, default=DEFAULT_LIMIT, help="max results (0 = all)")
    props.add_argument("--max-events", type=int, default=10, help="cap per-event prop calls (credits)")
    props.add_argument("--save-json", default=None)
    props.add_argument("--save-csv", default=None)
    props.add_argument("--save-chart", default=None, help=chart_help)
    props.set_defaults(func=cmd_props)

    report = sub.add_parser("report", help="PDF report: top +EV props + top arbitrage.")
    report.add_argument("--sport", default=None)
    report.add_argument("--event", default=None)
    report.add_argument("--markets", default="player_points")
    report.add_argument("--min-edge", type=float, default=2.0)
    report.add_argument("--props-limit", type=int, default=50)
    report.add_argument("--arb-limit", type=int, default=50)
    report.add_argument("--max-events", type=int, default=10)
    report.add_argument("--out", default="report.pdf", help="output PDF path")
    report.set_defaults(func=cmd_report)
    return p


def main(argv: list[str] | None = None) -> int:
    args = build_parser().parse_args(argv)
    try:
        return args.func(args)
    except OddsApiError as exc:
        print(f"Error: {exc}", file=sys.stderr)
        return 1


if __name__ == "__main__":
    sys.exit(main())
