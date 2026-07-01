import pytest

from super_ev.config import Settings
from super_ev.ev_scanner import scan_ev
from super_ev import mock_data

matplotlib = pytest.importorskip("matplotlib")
from super_ev.viz import chart_from_ev, render_value_chart  # noqa: E402


def test_render_value_chart_writes_png(tmp_path):
    out = tmp_path / "chart.png"
    render_value_chart(["A", "B", "C"], [12.0, 1.5, -6.0], str(out), title="t")
    assert out.exists() and out.stat().st_size > 0


def test_render_handles_empty(tmp_path):
    out = tmp_path / "empty.png"
    render_value_chart([], [], str(out))
    assert out.exists()


def test_build_pdf_report_multipage(tmp_path):
    from super_ev.viz import build_pdf_report
    out = tmp_path / "report.pdf"
    sections = [
        {"labels": ["A", "B"], "values": [5.0, 2.0], "title": "Props"},
        {"labels": ["X", "Y"], "values": [3.0, 1.0], "title": "Arbs"},
    ]
    build_pdf_report(sections, str(out))
    assert out.exists() and out.read_bytes()[:4] == b"%PDF"


def test_chart_from_ev_uses_results(tmp_path):
    events = mock_data.mock_events("basketball_nba")
    s = Settings(api_key="t")
    s.min_edge_pct = -100  # include both sides so we get green AND red
    results = scan_ev(events, ["h2h"], s)
    out = tmp_path / "ev.png"
    chart_from_ev(results, str(out))
    assert out.exists() and out.stat().st_size > 0
