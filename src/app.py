"""Streamlit dashboard. Run with python -m streamlit run src/app.py."""

import json
from datetime import datetime

import streamlit as st

from market_sentiment.config import OUTPUT_DIR
from market_sentiment.main import analyze_ticker, available_providers, parse_tickers
from portfolios import load_portfolios, save_portfolios

PORTFOLIO_FILE = OUTPUT_DIR / "saved_portfolios.json"
ENGINES = {"local": "Local · VADER", "openai": "OpenAI", "gemini": "Google Gemini"}
SOURCES = {"news": "News", "reddit": "Reddit", "tweets": "X"}
state = st.session_state


def log(message: str) -> None:
    state.activity = [f"{datetime.now():%H:%M:%S}  {message}", *state.activity[:99]]


def load_selection() -> None:
    if state.selected:
        state.symbols = ", ".join(state.saved[state.selected])
    state.confirm_delete = False


def edit_portfolio(action: str) -> None:
    saved = state.saved.copy()
    old_name = state.selected
    new_name = state.name.strip()
    if action != "delete" and (not new_name or new_name in saved):
        state.problem = "Choose a new, unused portfolio name."
        return
    if action == "save":
        try:
            saved[new_name] = parse_tickers(state.symbols)
        except ValueError:
            state.problem = "Enter valid tickers before saving."
            return
    elif action == "rename":
        saved[new_name] = saved.pop(old_name)
    elif action == "delete" and state.confirm_delete:
        del saved[old_name]
        new_name = ""
    else:
        return

    try:
        save_portfolios(PORTFOLIO_FILE, state.saved, saved)
    except (OSError, ValueError):
        state.problem = "Could not save. Check file permissions and reload to see any changes."
        return
    state.saved = saved
    state.selected = new_name
    state.name = ""
    state.confirm_delete = False
    messages = {
        "save": "Portfolio saved",
        "rename": "Portfolio renamed",
        "delete": "Portfolio deleted",
    }
    log(messages[action])


def portfolio_controls() -> None:
    st.subheader("Portfolios")
    if "saved" not in state:
        try:
            state.saved = load_portfolios(PORTFOLIO_FILE)
        except (OSError, ValueError):
            st.warning(
                "Cannot read saved_portfolios.json. Check the file and reload to edit portfolios."
            )
            return
    st.selectbox(
        "Load portfolio",
        ["", *state.saved],
        format_func=lambda name: name or "Manual entry",
        key="selected",
        on_change=load_selection,
    )
    st.text_input("New portfolio name", key="name", placeholder="e.g. Semiconductors")
    st.button("Save as new", on_click=edit_portfolio, args=("save",), width="stretch")
    if state.selected:
        with st.expander("Manage selected portfolio"):
            st.button("Rename using new name", on_click=edit_portfolio, args=("rename",))
            confirm = st.checkbox("Confirm deletion", key="confirm_delete")
            st.button(
                "Delete portfolio", disabled=not confirm, on_click=edit_portfolio, args=("delete",)
            )
    if "problem" in state:
        st.error(state.pop("problem"))
    st.caption("Portfolio lists are saved on this computer.")


def run_analysis(symbols: list[str], demo: bool, model: str, refresh: bool) -> None:
    state.reports = []
    state.failures = []
    for ticker in symbols:
        try:
            report = analyze_ticker(ticker, demo=demo, model=model, force_refresh=refresh)
        except Exception:  # noqa: BLE001 - sanitize exceptions at the UI boundary
            # SDK exceptions may contain URLs, headers or user credentials.
            state.failures.append(ticker)
            log(f"{ticker} · Analysis failed")
        else:
            state.reports.append(report)
            log(f"{ticker} · {'Demo' if demo else 'Live mode'} · {report['sentiment']}")


def polarity_bar(score: float) -> None:
    """A zero-centered, fixed-range scale. Only computed numbers enter the HTML."""
    width = abs(float(score)) * 50
    start = 50 - width if score < 0 else 50
    color = "#B33B36" if score < 0 else "#096959"
    st.html(
        f"""
        <div aria-hidden="true" style="position:relative;background:#E0E9EB;height:8px;border-radius:6px">
          <div style="position:absolute;left:{start}%;width:{width}%;height:100%;
                      background:{color};border-radius:6px"></div>
          <div style="position:absolute;left:50%;width:2px;top:-3px;height:14px;background:#536972"></div>
        </div>
        """
    )


def show_report(report: dict) -> None:
    ticker = report["ticker"]
    score = report["score"]
    with st.container(border=True):
        left, right = st.columns([3, 2], vertical_alignment="center")
        with left:
            st.subheader(ticker, anchor=False)
            tone = report["sentiment"]
            st.badge(tone, color={"Positive": "green", "Negative": "red"}.get(tone, "gray"))
        with right:
            st.metric("Mean polarity", "—" if score is None else f"{score:+.3f}")
        if score is not None:
            polarity_bar(score)
        st.text(report["summary"])
        st.caption(f"Summary · {ENGINES[report['model']]}")
        for warning in report["warnings"]:
            st.warning(warning)
        st.caption("   ·   ".join(f"{title}  {len(report[key])}" for key, title in SOURCES.items()))
        with st.expander("View source text"):
            for key, title in SOURCES.items():
                st.markdown(f"**{title}** · {report['sources'][key]}")
                for item in report[key]:
                    st.text(item)
        st.download_button(
            f"Download {ticker} JSON",
            json.dumps(report, indent=2, ensure_ascii=False),
            file_name=f"{ticker}_{'demo' if report['demo'] else 'sentiment'}.json",
            mime="application/json",
            icon=":material/download:",
        )


def dashboard() -> None:
    st.set_page_config(
        page_title="Market sentiment", page_icon=":material/monitoring:", layout="wide"
    )
    state.setdefault("symbols", "AAPL, TSLA")
    state.setdefault("activity", [])
    with st.sidebar:
        portfolio_controls()

    st.html(
        """
        <style>
          [data-testid="stMainBlockContainer"] { padding-top: 3.75rem; }
          [data-testid="stCaptionContainer"], [data-testid="stCaptionContainer"] p {
            color: #435C66;
            opacity: 1;
          }
          @media (max-width: 640px) {
            [data-testid="stMainBlockContainer"] h1 {
              font-size: clamp(1.6rem, 8vw, 2.1rem);
              padding-block: 0.4rem 0;
            }
          }
        </style>
        """
    )
    st.title("Market sentiment", anchor=False)
    st.write("Compare the tone of news headlines, Reddit posts and posts on X.")
    mode = st.radio(
        "Data mode",
        ["Offline demo", "Live sources"],
        horizontal=True,
        label_visibility="collapsed",
    )
    demo = mode != "Live sources"
    model = "local"
    refresh = False
    if demo:
        st.caption("Synthetic examples scored locally with VADER. No network requests or API keys.")
    else:
        configured = available_providers()
        models = ["local"] + [key for key in ("openai", "gemini") if configured[key]]
        controls, cache = st.columns(2, vertical_alignment="bottom")
        model = controls.selectbox("Summary engine", models, format_func=ENGINES.get)
        refresh = cache.checkbox("Bypass cached data")
        sources = ["News"] + [SOURCES[key] for key in ("reddit", "tweets") if configured[key]]
        st.caption(
            "Enabled sources · " + " / ".join(sources) + ". Configure additional providers in .env."
        )
        if model != "local":
            st.info(
                f"Analysis sends the ticker and collected text to {ENGINES[model]}. API fees may apply."
            )

    fields, run = st.columns([4, 1], vertical_alignment="bottom")
    fields.text_input("Tickers, separated by commas", key="symbols", placeholder="AAPL, TSLA")
    clicked = run.button("Analyze", type="primary", width="stretch")
    selection = (state.symbols, demo, model, refresh)
    if clicked or ("reports" not in state and demo):
        state.last_selection = selection
        try:
            symbols = parse_tickers(state.symbols)
        except ValueError:
            st.error("Enter valid, comma-separated ticker symbols.")
            state.reports = []
            state.failures = []
        else:
            with st.spinner("Analyzing tickers…"):
                run_analysis(symbols, demo, model, refresh)

    if state.get("last_selection") == selection:
        for ticker in state.failures:
            st.error(f"{ticker} could not be analyzed. Check the connection and provider settings.")
        if state.reports:
            st.subheader("Demo results" if demo else "Latest results")
            st.caption(
                "Mean VADER polarity ranges from −1 (negative) to +1 (positive). "
                "A dash indicates no data."
            )
            for index in range(0, len(state.reports), 2):
                row = state.reports[index : index + 2]
                for column, report in zip(st.columns(len(row)), row, strict=True):
                    with column:
                        show_report(report)
    else:
        st.info("Select Analyze to see results for the current tickers and settings.")

    with st.sidebar:
        st.divider()
        with st.expander("Session activity"):
            if state.activity:
                st.code("\n".join(state.activity), language=None, wrap_lines=True)
                st.button("Clear activity", on_click=state.activity.clear)
            else:
                st.caption("No activity in this session.")


if __name__ == "__main__":
    dashboard()
