"""No provider calls or real user files are used by these tests."""

import json
import os
import runpy
import sys
import time
from unittest.mock import Mock

import pytest

import cleanup
from market_sentiment import api_call, config, main, sentiment, storage, twitter_scraper


@pytest.fixture(autouse=True)
def isolated(tmp_path, monkeypatch):
    monkeypatch.setattr(config, "PROJECT_ROOT", tmp_path)
    monkeypatch.setattr(config, "OUTPUT_DIR", tmp_path / "output")
    for name in config.settings():
        monkeypatch.delenv(name, raising=False)
    for key in api_call.FETCHERS:
        monkeypatch.setitem(api_call.FETCHERS, key, lambda _: pytest.fail("Unexpected live fetch"))
    monkeypatch.setattr(main, "stock_filters", lambda _: pytest.fail("Unexpected fundamentals"))
    for key in main.SUMMARIZERS:
        monkeypatch.setitem(main.SUMMARIZERS, key, lambda *a, **kw: pytest.fail("Unexpected model"))


def test_local_configuration_only(tmp_path, monkeypatch):
    child = tmp_path / "child"
    child.mkdir()
    name = "GEMINI_API_KEY"
    (tmp_path / ".env").write_text(f"{name}=from_file\n")
    monkeypatch.chdir(child)
    assert config.available_providers()["gemini"]
    assert name not in os.environ
    monkeypatch.setattr(config, "PROJECT_ROOT", child)
    assert not any(config.available_providers().values())
    monkeypatch.setenv(name, "from_env")
    monkeypatch.setattr(config, "PROJECT_ROOT", tmp_path)
    assert config.settings()[name] == "from_env"
    monkeypatch.setenv(name, "")
    assert not config.available_providers()["gemini"]


def test_symbols_are_validated_before_access():
    assert main.parse_tickers("aapl, Aapl, brk.b, BTC-USD") == ["AAPL", "BRK.B", "BTC-USD"]
    for raw in (" ", "../danger", "x\\y", "NUL", "COM1.T", "XX:Y", "A?B", "＄ABC", "a\nb"):
        with pytest.raises(ValueError):
            main.analyze_ticker(raw)
    with pytest.raises(ValueError):
        main.parse_tickers(" , ")
    assert not config.OUTPUT_DIR.exists()


def test_demo_is_offline_even_when_extra_options_are_selected(monkeypatch, capsys):
    monkeypatch.setattr(main, "available_providers", lambda: pytest.fail("Reading settings"))
    assert (
        main.cli(["aapl", "NVDA,TSLA", "--model", "gemini", "--fundamentals", "--demo", "--json"])
        == 0
    )
    reports = json.loads(capsys.readouterr().out)
    assert [r["sentiment"] for r in reports] == ["Positive", "Neutral", "Negative"]
    assert all(r["demo"] and r["model"] == "local" for r in reports)
    assert not config.OUTPUT_DIR.exists()


def test_no_data_is_distinct_from_neutral(monkeypatch, capsys):
    monkeypatch.setitem(api_call.FETCHERS, "news", lambda _: ["", "  "])
    assert main.cli(["ABC", "--json"]) == 1
    [report] = json.loads(capsys.readouterr().out)
    assert report["score"] is None and report["sentiment"] == "No data"
    assert report["sources"] == {
        "news": "Empty",
        "reddit": "Not configured",
        "tweets": "Not configured",
    }
    assert sentiment.evaluate(["Annual report posted."])[:2] == (0, "Neutral")


def test_cache_recovery_and_expiry(monkeypatch):
    fetch = Mock(return_value=["Excellent earnings!"])
    monkeypatch.setitem(api_call.FETCHERS, "news", fetch)
    path = config.OUTPUT_DIR / "news/news_ABC.json"
    path.parent.mkdir(parents=True)
    path.write_text("not json")
    report = main.analyze_ticker("abc")
    assert report["sources"]["news"] == "Live"
    assert report["score"] > 0
    stamp = path.stat().st_mtime_ns
    assert main.analyze_ticker("abc")["sources"]["news"] == "Cached"
    fetch.assert_called_once_with("ABC")
    fetch.side_effect = RuntimeError("sensitive response")
    fallback = main.analyze_ticker("abc", force_refresh=True)
    assert fallback["warnings"] and "sensitive" not in str(fallback)
    assert fallback["sources"]["news"] == "Cached"
    assert path.stat().st_mtime_ns == stamp
    old = time.time() - api_call.CACHE_SECONDS - 60
    os.utime(path, (old, old))
    failed = main.analyze_ticker("abc")
    assert failed["score"] is None and failed["sources"]["news"] == "Unavailable"
    assert json.loads(path.read_text()) == ["Excellent earnings!"]


def test_empty_refresh_replaces_cache_and_excludes_prior_text_from_summaries(monkeypatch):
    fetch = Mock(side_effect=[["Prior text"], []])
    monkeypatch.setitem(api_call.FETCHERS, "news", fetch)
    monkeypatch.setenv("OPENAI_API_KEY", "test-value")
    summarize = Mock(return_value="Should not be used")
    monkeypatch.setitem(main.SUMMARIZERS, "openai", summarize)
    assert main.analyze_ticker("abc")["news"] == ["Prior text"]
    refreshed = main.analyze_ticker("abc", force_refresh=True, model="openai")
    assert refreshed["sources"]["news"] == "Empty"
    assert json.loads((config.OUTPUT_DIR / "news/news_ABC.json").read_text()) == []
    later = main.analyze_ticker("abc", model="openai")
    assert later["news"] == [] and later["score"] is None
    assert fetch.call_count == 2
    summarize.assert_not_called()


def test_summary_and_fundamentals_export(monkeypatch):
    monkeypatch.setitem(api_call.FETCHERS, "news", lambda _: ["Excellent results"])
    monkeypatch.setattr(main, "stock_filters", lambda ticker: {"Sector": "Industry"})
    missing = main.analyze_ticker("abc", model="openai")
    assert missing["warnings"] and missing["model"] == "local"
    monkeypatch.setenv("OPENAI_API_KEY", "test-value")
    summarize = Mock(return_value="A concise summary.")
    monkeypatch.setitem(main.SUMMARIZERS, "openai", summarize)
    report = main.analyze_ticker("abc", model="openai", fundamentals=True)
    assert report["value_filters"]["Sector"] == "Industry"
    assert report["summary"] == "A concise summary." and report["model"] == "openai"
    assert report["score"] == missing["score"]
    assert "test-value" not in str(summarize.call_args)
    path = config.OUTPUT_DIR / "results/ABC_filters.json"
    assert json.loads(path.read_text()) == report
    summarize.side_effect = ValueError("private error")
    fallback = main.analyze_ticker("abc", model="openai")
    assert fallback["warnings"] and fallback["model"] == "local"
    assert "private" not in path.read_text()


@pytest.mark.parametrize("raw", ["plain text", "{}", '{"summary": []}', '{"summary":"  "}'])
def test_only_valid_summary_text_is_accepted(raw):
    with pytest.raises((ValueError, TypeError)):
        sentiment.parse_summary(raw)
    assert sentiment.parse_summary('{"summary":" Example. "}') == "Example."


def test_atomic_write_keeps_previous_file_on_failure(tmp_path):
    path = tmp_path / "existing.json"
    storage.write_json(path, {"previous": True})
    with pytest.raises(ValueError):
        storage.write_json(path, {"invalid": float("nan")})
    assert json.loads(path.read_text()) == {"previous": True}
    assert list(tmp_path.iterdir()) == [path]


def test_transient_x_errors_retry_but_rate_limits_do_not(monkeypatch):
    retry = Mock(status_code=503)
    ok = Mock(status_code=200)
    ok.json.return_value = {"data": [{"text": "test"}]}
    limited = Mock(status_code=429)
    limited.raise_for_status.side_effect = RuntimeError("rate limited")
    get = Mock(side_effect=[retry, ok, limited])
    monkeypatch.setattr(twitter_scraper.requests, "get", get)
    monkeypatch.setattr(twitter_scraper.time, "sleep", Mock())
    assert twitter_scraper.fetch_tweets_with_retry("abc") == ["test"]
    with pytest.raises(RuntimeError):
        twitter_scraper.fetch_tweets_with_retry("abc")
    assert get.call_count == 3


def test_cleanup_rejects_abbreviated_apply(monkeypatch):
    monkeypatch.setattr(sys, "argv", ["cleanup.py", "--app"])
    with pytest.raises(SystemExit) as exc:
        runpy.run_path(cleanup.__file__, run_name="__main__")
    assert exc.value.code == 2


def test_cleanup_previews_and_skips_portfolios():
    root = config.OUTPUT_DIR
    for file in ["saved_portfolios.json", "news/custom.json", "news/news_ABC.json"]:
        storage.write_json(root / file, [])
        old = time.time() - 2 * 86400
        os.utime(root / file, (old, old))
    assert cleanup.cleanup_all() == 0
    assert (root / "news/news_ABC.json").exists()
    assert cleanup.cleanup_all(apply=True) == 0
    assert not (root / "news/news_ABC.json").exists()
    assert (root / "news/custom.json").exists()
    assert (root / "saved_portfolios.json").exists()


def test_disabled_sources_are_excluded_even_when_cache_is_fresh(monkeypatch):
    storage.write_json(config.OUTPUT_DIR / "news/reddit_ABC.json", ["Cached private source"])
    storage.write_json(config.OUTPUT_DIR / "tweets/tweets_ABC.json", ["Cached private source"])
    monkeypatch.setitem(api_call.FETCHERS, "news", lambda _: ["Great news!"])
    monkeypatch.setenv("GEMINI_API_KEY", "test-value")
    summarize = Mock(return_value="An example.")
    monkeypatch.setitem(main.SUMMARIZERS, "gemini", summarize)
    report = main.analyze_ticker("abc", model="gemini")
    assert report["sources"]["reddit"] == report["sources"]["tweets"] == "Not configured"
    assert "Cached private source" not in str(report)
    summarize.assert_called_once_with("ABC", news=["Great news!"], reddit=[], tweets=[])


def test_real_summary_adapters_parse_provider_envelopes_without_sending_credentials(monkeypatch):
    from unittest.mock import MagicMock

    from market_sentiment.gemini_summarizer import summarize_with_gemini
    from market_sentiment.gpt_summarizer import summarize_with_gpt

    model = "configured-model"
    marker = "private-test-marker"
    for name in ("OPENAI", "GEMINI"):
        monkeypatch.setenv(f"{name}_API_KEY", marker)
        monkeypatch.setenv(f"{name}_MODEL", model)

    openai = MagicMock()
    create = openai.return_value.__enter__.return_value.chat.completions.create
    create.return_value.choices[0].message.content = '{"summary":"First."}'
    monkeypatch.setattr("openai.OpenAI", openai)
    assert summarize_with_gpt("AAA", ["Topic"], [], []) == "First."
    assert create.call_args.kwargs["model"] == model
    assert marker not in str(create.call_args)

    gemini = MagicMock()
    generate = gemini.return_value.__enter__.return_value.models.generate_content
    generate.return_value.text = '{"summary":"Second."}'
    monkeypatch.setattr("google.genai.Client", gemini)
    assert summarize_with_gemini("AAA", ["Topic"], [], []) == "Second."
    assert generate.call_args.kwargs["model"] == model
    assert marker not in str(generate.call_args)
