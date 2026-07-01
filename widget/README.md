# FanDuel Value Widget

A self-contained, dependency-free widget that shows **FanDuel** odds with
this project's **+EV value layer** — dark green = best value → dark red =
poor value. It mirrors The Odds API's single-bookmaker widget
(`bookmakerKeys=fanduel`) but adds the de-vigged-consensus / expected-value
analysis the scanner computes.

It's one HTML file with inline CSS + vanilla JS, so it works as an
`<iframe>`, a dropped-in component, or pasted into a **Claude Artifact**.

## Quick start

Open `fanduel-widget.html` directly (it renders bundled sample data with
no key or network), or embed it:

```html
<iframe
  src="fanduel-widget.html?view=ev&theme=dark&limit=25&dataUrl=ev.json"
  style="width:560px;height:680px;border:0;border-radius:12px"
  title="FanDuel Value Board"></iframe>
```

## Feeding it live data

The widget reads the JSON the scanner already exports:

```bash
python main.py ev    --save-json ev.json      # +EV game lines
python main.py arb   --save-json arb.json      # arbitrage
python main.py props --save-json props.json    # player props
```

Point `dataUrl` at one of those files (or an endpoint that serves it).
The widget accepts either a bare array (uses the current `view`) or a
combined object `{ "ev": [...], "arb": [...], "props": [...] }`.

## Config (query param **or** `window.SUPER_EV_WIDGET` key)

| Option    | Default        | Meaning                                            |
|-----------|----------------|----------------------------------------------------|
| `view`    | `ev`           | `ev` \| `arb` \| `props`                           |
| `theme`   | `light`        | `light` \| `dark`                                  |
| `limit`   | `25`           | max rows shown                                     |
| `evScale` | `8`            | value (%) that maps to the deepest green / red     |
| `dataUrl` | *(sample)*     | JSON endpoint; omit to use bundled sample data     |
| `title`   | *(default)*    | header text                                        |

```html
<script>
  window.SUPER_EV_WIDGET = { view: "ev", theme: "dark", limit: 20, dataUrl: "ev.json" };
</script>
<script src="fanduel-widget.js-or-inline"></script>
```

## Data fields used

Each row reads `selection`, `event_name`, `market`, `american_odds`, and
the value (`ev_pct`, or `profit_percent` for arbitrage); `consensus_true_prob`
and `edge_pct` are shown when present. These match the scanner's
`EVOpportunity` / `ArbOpportunity` / prop dictionaries verbatim.

## Relationship to The Odds API widget

The Odds API's hosted widget is an iframe to
`widget.the-odds-api.com/v1/sports/{sportKey}/events/?accessKey=...&bookmakerKeys=fanduel&markets=...`
and needs a separate **widget access key** + affiliate links configured on
your account. See `embed-odds-api-reference.html` for that template. This
custom widget instead renders **your** scanner's value analysis, so it can
run fully offline (and inside a Claude Artifact).
