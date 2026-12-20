"""Optional OpenAI summary. Credentials stay out of prompts and local reports."""

from .config import settings
from .sentiment import parse_summary, summary_prompt


def summarize_with_gpt(ticker: str, news: list, reddit: list, tweets: list) -> str:
    from openai import OpenAI

    values = settings()
    with OpenAI(api_key=values["OPENAI_API_KEY"], timeout=30, max_retries=1) as client:
        response = client.chat.completions.create(
            model=values["OPENAI_MODEL"] or "gpt-4o-mini",
            messages=[{"role": "user", "content": summary_prompt(ticker, news, reddit, tweets)}],
            response_format={"type": "json_object"},
        )
    return parse_summary(response.choices[0].message.content)
