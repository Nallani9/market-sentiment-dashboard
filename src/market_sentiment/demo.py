"""Fictional scenarios for exploring the dashboard without network access."""


def sample_items(ticker: str) -> dict[str, list[str]]:
    # A small set of repeatable, distinct scenarios for side-by-side comparisons.
    scenario = {"AAPL": 0, "AMD": 0, "NVDA": 1, "TSLA": 2}.get(ticker, sum(map(ord, ticker)) % 3)
    news, reddit, tweets = [
        (
            ["New product earns excellent reviews", "Strong demand boosts sales outlook"],
            ["Happy with the improved design.", "The launch was a success!"],
            ["Great results from the new team.", "Investors welcome better guidance."],
        ),
        (
            ["Company sets date for annual meeting", "Quarterly report due on Friday"],
            ["When does the webcast start?", "The slides are on the company website."],
            ["New filing released.", "Tracking the next update."],
        ),
        (
            ["Supply delays hurt deliveries", "Sales decline amid weak demand"],
            ["Worried about another delay.", "The launch was disappointing."],
            ["Bad news for margins.", "Customers frustrated by the outage."],
        ),
    ][scenario]
    return {"news": news, "reddit": reddit, "tweets": tweets}
