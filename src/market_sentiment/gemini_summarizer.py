"""Optional Gemini summary using the Google Gen AI SDK."""

from .config import settings
from .sentiment import parse_summary, summary_prompt


def summarize_with_gemini(ticker: str, news: list, reddit: list, tweets: list) -> str:
    from google import genai

    values = settings()
    with genai.Client(api_key=values["GEMINI_API_KEY"], http_options={"timeout": 30000}) as client:
        response = client.models.generate_content(
            model=values["GEMINI_MODEL"] or "gemini-2.5-flash",
            contents=summary_prompt(ticker, news, reddit, tweets),
            config={"response_mime_type": "application/json"},
        )
    return parse_summary(response.text)
