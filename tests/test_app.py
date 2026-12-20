"""Exercise the dashboard with isolated portfolio storage and no external calls."""

import json
from pathlib import Path

import pytest
from streamlit.testing.v1 import AppTest

from market_sentiment import config, main


@pytest.fixture
def app(tmp_path, monkeypatch):
    monkeypatch.setattr(config, "PROJECT_ROOT", tmp_path)
    monkeypatch.setattr(config, "OUTPUT_DIR", tmp_path / "output")
    monkeypatch.setattr(
        main,
        "available_providers",
        lambda: dict.fromkeys(("reddit", "tweets", "openai", "gemini"), False),
    )
    return AppTest.from_file(str(Path(__file__).parents[1] / "src/app.py"), default_timeout=15)


def click(app, label):
    next(button for button in app.button if button.label == label).click().run()
    assert not app.exception


def test_demo_and_validation(app, tmp_path):
    app.run()
    assert not app.exception
    assert [report["ticker"] for report in app.session_state["reports"]] == ["AAPL", "TSLA"]
    assert all(report["demo"] for report in app.session_state["reports"])
    assert not (tmp_path / "output").exists()
    app.text_input(key="symbols").input("../invalid").run()
    click(app, "Analyze")
    assert app.error and app.session_state["reports"] == []
    click(app, "Clear activity")
    assert not app.session_state["activity"]


def test_single_ticker_field_drives_portfolio_and_analysis(app, tmp_path):
    path = tmp_path / "output/saved_portfolios.json"
    path.parent.mkdir()
    path.write_text('{"Existing": ["IBM"]}')
    app.run()
    app.selectbox(key="selected").select("Existing").run()
    assert app.text_input(key="symbols").value == "IBM"
    app.text_input(key="symbols").input("amd, AMD, msft").run()
    app.text_input(key="name").input("Tech").run()
    click(app, "Save as new")
    assert json.loads(path.read_text())["Tech"] == ["AMD", "MSFT"]
    click(app, "Analyze")
    assert [report["ticker"] for report in app.session_state["reports"]] == ["AMD", "MSFT"]
    app.text_input(key="name").input("Existing").run()
    click(app, "Rename using new name")
    assert app.error
    app.text_input(key="name").input("Chips").run()
    click(app, "Rename using new name")
    assert json.loads(path.read_text()) == {"Existing": ["IBM"], "Chips": ["AMD", "MSFT"]}
    app.checkbox(key="confirm_delete").check().run()
    click(app, "Delete portfolio")
    assert json.loads(path.read_text()) == {"Existing": ["IBM"]}


def test_live_mode_explicit_and_provider_errors_private(app, monkeypatch):
    app.run()
    calls = []

    def fail(ticker, **kwargs):
        calls.append((ticker, kwargs))
        raise RuntimeError("private provider exception")

    monkeypatch.setattr(main, "analyze_ticker", fail)
    app.radio[0].set_value("Live sources").run()
    assert not calls and not app.metric
    app.text_input(key="symbols").input("AMD").run()
    next(box for box in app.checkbox if box.label == "Bypass cached data").check().run()
    click(app, "Analyze")
    assert calls == [("AMD", {"demo": False, "model": "local", "force_refresh": True})]
    assert app.error
    assert "private provider exception" not in app.error[0].value
    assert "private provider exception" not in str(app.session_state["activity"])


def test_invalid_saved_file_does_not_block_demo_or_get_replaced(app, tmp_path):
    path = tmp_path / "output/saved_portfolios.json"
    path.parent.mkdir()
    path.write_text("invalid")
    app.run()
    assert app.warning and app.metric and not app.exception
    assert path.read_text() == "invalid"


def test_missing_sources_show_no_score(app, monkeypatch):
    app.run()
    monkeypatch.setattr(main, "collect", lambda *args, **kwargs: ([], "Unavailable"))
    monkeypatch.setattr(main, "save_filtered_data", lambda *args: None)
    app.radio[0].set_value("Live sources").run()
    app.text_input(key="symbols").input("IBM").run()
    click(app, "Analyze")
    assert app.metric[0].value == "—"
    assert app.session_state["reports"][0]["sentiment"] == "No data"
    app.text_input(key="symbols").input("MSFT").run()
    assert not app.metric
