"""Color-coded value charts.

Renders scan results as a horizontal bar chart where each bet is colored
on a gradient: dark green = best value, light green = okay, pink =
slightly poor, dark red = poor value. The good/poor boundary is anchored
at 0 (zero edge / zero profit), so green always means a real edge.

matplotlib is imported lazily so the rest of the package works without
it installed (it's an optional `viz` extra).
"""

from __future__ import annotations

from typing import Any, Sequence


# Gradient stops, worst (0.0) -> best (1.0). 0.5 is the poor/good boundary.
_GRADIENT = [
    (0.00, "#7f0000"),  # dark red    - poor value
    (0.22, "#e03131"),  # red
    (0.42, "#ffc9c9"),  # light pink  - slightly poor
    (0.50, "#f1f3f5"),  # neutral hairline at zero
    (0.58, "#b2f2bb"),  # light green - okay value
    (0.78, "#37b24d"),  # green
    (1.00, "#0b5d1e"),  # dark green  - best value
]


def _rows(results: Sequence[Any]) -> list[dict[str, Any]]:
    return [r.as_dict() if hasattr(r, "as_dict") else dict(r) for r in results]


def _norm(vmin: float, vmax: float):
    """A norm that puts 0 at the gradient midpoint regardless of range."""
    from matplotlib.colors import Normalize, TwoSlopeNorm

    if vmin < 0 < vmax:
        return TwoSlopeNorm(vmin=vmin, vcenter=0.0, vmax=vmax)
    if vmin >= 0:  # all good -> use the green half only
        span = vmax if vmax > 0 else 1.0
        return Normalize(vmin=-span, vmax=span)
    # all poor -> red half only
    span = -vmin if vmin < 0 else 1.0
    return Normalize(vmin=-span, vmax=span)


def render_value_chart(
    labels: Sequence[str],
    values: Sequence[float],
    path: str,
    *,
    title: str = "Best Value Bets",
    value_suffix: str = "%",
    value_axis: str = "Value",
    subtitle: str | None = None,
) -> str:
    """Render a horizontal, gradient-colored value chart to `path` (PNG)."""
    import matplotlib
    matplotlib.use("Agg")
    fig = _build_figure(labels, values, title=title, value_suffix=value_suffix,
                        value_axis=value_axis, subtitle=subtitle)
    fig.savefig(path, dpi=150, bbox_inches="tight")
    import matplotlib.pyplot as plt
    plt.close(fig)
    return path


def _build_figure(labels, values, *, title, value_suffix="%", value_axis="Value", subtitle=None):
    """Build (but do not save) a gradient value-chart figure."""
    import matplotlib.pyplot as plt
    from matplotlib.cm import ScalarMappable
    from matplotlib.colors import LinearSegmentedColormap

    cmap = LinearSegmentedColormap.from_list("value", _GRADIENT)

    if not values:
        fig, ax = plt.subplots(figsize=(8, 2))
        ax.text(0.5, 0.5, "No opportunities to chart", ha="center", va="center", fontsize=14)
        ax.set_title(title, fontsize=14, fontweight="bold")
        ax.axis("off")
        return fig

    order = sorted(range(len(values)), key=lambda i: values[i])  # best at top
    labels = [labels[i] for i in order]
    values = [values[i] for i in order]

    norm = _norm(min(values), max(values))
    colors = [cmap(norm(v)) for v in values]

    n = len(values)
    row_h = 0.5 if n <= 20 else 0.26 if n <= 40 else 0.2
    label_fs = 9 if n <= 20 else 7 if n <= 40 else 6
    val_fs = 8 if n <= 20 else 6 if n <= 40 else 5
    fig, ax = plt.subplots(figsize=(11, max(2.2, row_h * n + 1.6)))
    bars = ax.barh(range(n), values, color=colors, edgecolor="#333", linewidth=0.3)

    ax.set_yticks(range(n))
    ax.set_yticklabels(labels, fontsize=label_fs)
    ax.set_ylim(-0.6, n - 0.4)
    ax.axvline(0, color="#888", linewidth=0.8)
    ax.set_xlabel(f"{value_axis} ({value_suffix.strip() or '%'})")
    ax.set_title(title, fontsize=14, fontweight="bold", pad=12)
    if subtitle:
        ax.text(0.0, 1.01, subtitle, transform=ax.transAxes, fontsize=9, color="#666")

    pad = (max(values) - min(values) or 1) * 0.01
    for bar, v in zip(bars, values):
        ax.text(v + (pad if v >= 0 else -pad), bar.get_y() + bar.get_height() / 2,
                f"{v:+.2f}{value_suffix}", va="center",
                ha="left" if v >= 0 else "right", fontsize=val_fs, fontweight="bold")

    ax.margins(x=0.15)
    ax.spines[["top", "right"]].set_visible(False)

    sm = ScalarMappable(norm=norm, cmap=cmap)
    cbar = fig.colorbar(sm, ax=ax, pad=0.02, fraction=0.035)
    cbar.set_label("poor value  ←   →  best value", fontsize=8)
    fig.tight_layout()
    return fig


def build_pdf_report(sections: Sequence[dict[str, Any]], path: str) -> str:
    """
    Write a multi-page PDF, one gradient chart per section.

    Each section is a dict: {labels, values, title, value_axis,
    value_suffix, subtitle}. Use for the combined "50 best +EV props +
    50 best arbitrage" report.
    """
    import matplotlib
    matplotlib.use("Agg")
    import matplotlib.pyplot as plt
    from matplotlib.backends.backend_pdf import PdfPages

    with PdfPages(path) as pdf:
        if not sections:
            fig = _build_figure([], [], title="No opportunities")
            pdf.savefig(fig, bbox_inches="tight")
            plt.close(fig)
        for sec in sections:
            fig = _build_figure(
                sec.get("labels", []), sec.get("values", []),
                title=sec.get("title", "Best Value Bets"),
                value_suffix=sec.get("value_suffix", "%"),
                value_axis=sec.get("value_axis", "Value"),
                subtitle=sec.get("subtitle"),
            )
            pdf.savefig(fig, bbox_inches="tight")
            plt.close(fig)
    return path


# -- adapters for the scanner result types ----------------------------

def chart_from_ev(results: Sequence[Any], path: str, *, title: str = "Best +EV Bets (FanDuel vs consensus)") -> str:
    rows = _rows(results)
    labels, values = [], []
    for r in rows:
        odds = r["american_odds"]
        odds_str = f"+{odds}" if odds > 0 else str(odds)
        labels.append(f"{r['selection']} {odds_str}  ·  {r['event_name']} [{r['market']}]")
        values.append(r["ev_pct"])
    return render_value_chart(
        labels, values, path, title=title, value_suffix="%", value_axis="Expected value",
        subtitle="green = +EV (bet pays more than it should) · red = -EV",
    )


def chart_from_arb(results: Sequence[Any], path: str, *, title: str = "Arbitrage Opportunities") -> str:
    s = _arb_section(results, title)
    return render_value_chart(s["labels"], s["values"], path, title=title,
                              value_suffix="%", value_axis=s["value_axis"], subtitle=s["subtitle"])


def chart_from_props(results: Sequence[Any], path: str, *, title: str = "Best +EV Player Props") -> str:
    s = _props_section(results, title)
    return render_value_chart(s["labels"], s["values"], path, title=title,
                              value_suffix="%", value_axis=s["value_axis"], subtitle=s["subtitle"])


# -- PDF section builders (used by build_pdf_report) -------------------

def _ev_section(results: Sequence[Any], title: str) -> dict[str, Any]:
    rows = _rows(results)
    labels, values = [], []
    for r in rows:
        odds = r["american_odds"]
        odds_str = f"+{odds}" if odds > 0 else str(odds)
        labels.append(f"{r['selection']} {odds_str}  ·  {r['event_name']} [{r['market']}]")
        values.append(r["ev_pct"])
    return {"labels": labels, "values": values, "title": title, "value_axis": "Expected value",
            "value_suffix": "%", "subtitle": "green = +EV (bet pays more than it should) · red = -EV"}


def _arb_section(results: Sequence[Any], title: str) -> dict[str, Any]:
    rows = _rows(results)
    return {"labels": [f"{r['event_name']} [{r['market']}]" for r in rows],
            "values": [r["profit_percent"] for r in rows], "title": title,
            "value_axis": "Guaranteed profit", "value_suffix": "%",
            "subtitle": "every bar is risk-free profit · darker green = bigger edge"}


def _props_section(results: Sequence[Any], title: str) -> dict[str, Any]:
    rows = _rows(results)
    labels, values = [], []
    for r in rows:
        odds = r["american_odds"]
        odds_str = f"+{odds}" if odds > 0 else str(odds)
        labels.append(f"{r['player']} {r['side']} {r['line']} {odds_str}  ·  {r['market']}")
        values.append(r["ev_pct"])
    return {"labels": labels, "values": values, "title": title, "value_axis": "Expected value",
            "value_suffix": "%", "subtitle": "best +EV player props · darker green = better value"}
