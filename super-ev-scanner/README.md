# Super EV Scanner

One consolidated sports-betting scanner that merges six earlier projects
into a single, tested package. It finds **+EV bets**, **risk-free
arbitrage**, and **player-prop value** from live odds — all on
[The Odds API v4](https://the-odds-api.com/) with one API key.

```
python main.py --mock ev  --sport basketball_nba --markets h2h --min-edge 1
python main.py --mock arb --sport americanfootball_nfl --market h2h
```

## What it does

| Command | Purpose | Source project consolidated |
|---------|---------|------------------------------|
| `ev`    | De-vig the consensus of sharp/other books, compare to your target book's **actual price**, flag +EV with edge, EV%, and Kelly stake | `fanduel-ev-scanner`, `ev_sports_betting` |
| `arb`   | Best price per outcome across books; if implied probs sum < 1, surface the arbitrage with a balanced **stake plan** | `arbitragefinder`, `arbitrage-betting-scanner-bot` |
| `props` | De-vig a book's two-way player props; optional line-adjustment vs an alternate platform | `sports-ev-bot` (math layer) |

Plus shared infrastructure folded in from every repo:
- **Correct odds math** — American/decimal conversions, de-vig, EV, Kelly (`oddsmath.py`)
- **One API client** for The Odds API v4, with graceful network-error handling (`api.py`)
- **Mock mode** for zero-credit offline runs and CI (`mock_data.py`)
- **CSV / JSON persistence** of results (`store.py`, replacing the MLB repo's DB sink)

## The +EV math (why this version is correct)

The original `fanduel-ev-scanner` de-vigged the *target* book's own line
and compared it to consensus — which only measures whether the line
*differs* from the market, not whether it's profitable. This version:

1. De-vigs **each other book** and averages → consensus *true* probability.
2. Compares that to the probability implied by the target book's **raw,
   vig-included price** (the number you actually bet at).
3. Flags **+EV** when `consensus_true_prob > book_implied_prob`.

Outcomes are matched across books by **name + point**, so "Over 45.5" is
never compared to "Over 47" and book-specific outcome ordering is
irrelevant.

## Install

```bash
pip install -e .            # or: pip install -r requirements.txt
pip install -e ".[viz]"     # add this for the color-coded chart feature
cp .env.example .env        # then add your ODDS_API_KEY
```

## Usage

```bash
# +EV across all default sports, save results
python main.py ev --min-edge 2 --save-csv output/ev.csv

# Arbitrage for one sport with a $250 bankroll per opportunity
python main.py arb --sport icehockey_nhl --market h2h --stake 250

# Evaluate a different book
python main.py --target-book draftkings ev --sport basketball_nba

# Offline (no key / no network)
python main.py --mock ev --sport basketball_nba --min-edge 1

# Color-coded value chart — PNG or PDF (dark green = best -> dark red = poor)
python main.py ev --min-edge 2 --save-chart output/value_chart.pdf
python main.py arb --sport icehockey_nhl --save-chart output/arbs.png

# Player props (+EV vs consensus), top 50 by default, as a chart
python main.py props --sport basketball_nba --limit 50 --save-chart props.pdf

# Combined PDF report: top 50 +EV props + top 50 arbitrage (one file)
python main.py report --sport basketball_nba --out report.pdf
```

Every scan is **ranked best-to-worst** and capped with `--limit` (default
**50**; use `--limit 0` to show all — handy when you narrow to a single
`--sport` or `--event` and want the full ranked board). Odds default to
the **US** region.

Set `ODDS_API_KEY` in the environment or `.env`. Use `--mock` (or
`SUPER_EV_MOCK=1`) to run against bundled sample data.

## Architecture

```
src/super_ev/
├── oddsmath.py     # conversions, de-vig, EV, Kelly  (pure, fully tested)
├── models.py       # OutcomePrice, EVOpportunity, ArbOpportunity
├── config.py       # env settings, book/sport lists
├── api.py          # The Odds API v4 client (+ mock)
├── mock_data.py    # faithful v4 sample payloads
├── ev_scanner.py   # +EV game-line logic
├── arb_scanner.py  # arbitrage + stake plans
├── props.py        # player-prop de-vig (ML projection = extension point)
├── store.py        # CSV / JSON output
└── cli.py          # unified `ev | arb | props` CLI
```

## Tests

```bash
pytest                       # 12 tests, all offline via mock data
```

## Not included (by design)

`sports-ev-bot`'s XGBoost/LightGBM **ML projection stack** (10k LOC, needs
pre-trained models, `nba_api` data, and The Odds API paid props tier) is
**not** bundled. `props.project_stat()` is left as a documented extension
point: drop a trained model in there to get the "Super Scanner" behaviour
(surface plays only where the AI projection and the de-vig math agree).

## Live data note

The scanners call `api.the-odds-api.com`. In a sandboxed environment with
a restricted egress policy that host may be blocked — runs then report a
clean network error and exit. Run in an environment that allows the host
(with `ODDS_API_KEY` set) for live results.
