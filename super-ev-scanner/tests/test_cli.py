from super_ev.cli import main


def test_cli_missing_key_exits_cleanly(monkeypatch, capsys):
    # No key and not in mock mode: should return non-zero with a friendly
    # message, not raise a traceback.
    monkeypatch.delenv("ODDS_API_KEY", raising=False)
    monkeypatch.delenv("SUPER_EV_MOCK", raising=False)
    rc = main(["ev", "--sport", "basketball_nba", "--markets", "h2h"])
    err = capsys.readouterr().err
    assert rc == 1
    assert "ODDS_API_KEY is not set" in err


def test_cli_ev_mock(capsys):
    rc = main(["--mock", "ev", "--sport", "basketball_nba", "--markets", "h2h", "--min-edge", "1"])
    out = capsys.readouterr().out
    assert rc == 0
    assert "+EV OPPORTUNITIES" in out
    assert "New York Knicks" in out


def test_cli_arb_mock(capsys):
    rc = main(["--mock", "arb", "--sport", "americanfootball_nfl", "--market", "h2h"])
    out = capsys.readouterr().out
    assert rc == 0
    assert "ARBITRAGE OPPORTUNITIES" in out
    assert "Buffalo Bills" in out


def test_cli_ev_saves(tmp_path, capsys):
    out_json = tmp_path / "ev.json"
    rc = main(["--mock", "ev", "--sport", "basketball_nba", "--markets", "h2h",
               "--min-edge", "1", "--save-json", str(out_json)])
    assert rc == 0
    assert out_json.exists()
    assert "New York Knicks" in out_json.read_text()
