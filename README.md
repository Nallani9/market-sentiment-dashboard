# Market Sentiment Dashboard

Compare the tone of news headlines, Reddit posts and posts on X for one or more tickers. The Streamlit dashboard starts with a synthetic offline demo. You can use the same analysis from a command line.

## Run locally

From this folder, use Python 3.11 or newer. On Windows, these PowerShell commands set up a fresh checkout. Run the last command on its own to reopen the dashboard after setup.

```powershell
git config --local core.hooksPath .githooks
python -m venv .venv
.\.venv\Scripts\python.exe -m pip install -e ".[dev]"
.\.venv\Scripts\python.exe -m streamlit run src/app.py
```

Open [the local dashboard](http://127.0.0.1:8501) or use the local address printed by Streamlit. The project configuration binds the server to this computer. On macOS or Linux, use `.venv/bin/python` in place of `.\.venv\Scripts\python.exe`.

- **Offline demo** uses made-up text and local VADER scoring. It works without credentials and never saves a live report.
- **Live sources** searches Google News RSS and any configured social providers. Choose a saved portfolio or enter a comma-separated list of tickers, then select **Analyze**. You can inspect the source text and download each report as JSON.
- **Mean polarity** runs from −1 to +1 across the available texts. A missing score means there were no usable items. VADER measures language tone. It provides no estimate of the probability of future returns.

## Local settings

For optional providers, create `.env` next to this README if you do not already have one. Fill in only the values you use. Keep the tracked `.env.example` blank.

```powershell
if (!(Test-Path -LiteralPath .env)) { Copy-Item -LiteralPath .env.example -Destination .env }
```

| Capability | Environment variables |
| --- | --- |
| News RSS and local summaries | None |
| Reddit search in r/wallstreetbets | `REDDIT_CLIENT_ID`, `REDDIT_CLIENT_SECRET`, `REDDIT_USER_AGENT` |
| X recent search | `TWITTER_BEARER_TOKEN` |
| OpenAI summaries | `OPENAI_API_KEY`, optional `OPENAI_MODEL` |
| Google Gemini summaries | `GEMINI_API_KEY`, optional `GEMINI_MODEL` |

Live data requests share the ticker with the selected sources. Selecting an AI provider sends the ticker and excerpts of the collected text to that provider. Provider access and charges depend on your account. Scoring always runs locally. If an external summary fails, the report shows a warning and uses the local summary.

Process environment variables take precedence over `.env`. The checkout stores portfolios in `output/saved_portfolios.json`, reports in `output/results/`, and source caches in `output/news/` and `output/tweets/`. Cached sources expire after 12 hours. Use **Bypass cached data** to request a refresh. Set `MARKET_SENTIMENT_HOME` in your shell to use a different directory for both `.env` and `output/`. The standalone installed CLI defaults to `~/.market-sentiment` outside an editable checkout.

## Command line

```powershell
.\.venv\Scripts\market-sentiment.exe AAPL TSLA --demo --json
.\.venv\Scripts\python.exe src/main.py --help
.\.venv\Scripts\python.exe src/cleanup.py
```

Omitting `--demo` makes a live request. Optional flags include `--refresh`, `--fundamentals` for company metrics, and `--model openai` or `--model gemini`. Cleanup previews generated reports, cached items and legacy prompts older than 24 hours. Only add `--apply` to remove the listed files. Saved portfolios are excluded.

## Before committing

Enable the Git hook once in each clone using the setup command above. The hook checks the Git index for ignored files, likely credentials and copies of local secret values. Keep credentials, downloaded reports and private data out of source files, examples and documentation. Review your staged changes even when the scanner passes.

```powershell
.\.venv\Scripts\python.exe -m pytest -q
.\.venv\Scripts\python.exe -m ruff check .
.\.venv\Scripts\python.exe -m ruff format --check .
.\.venv\Scripts\python.exe scripts/check_secrets.py
```
