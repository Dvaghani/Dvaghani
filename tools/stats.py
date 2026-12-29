"""Draws the stats card of the profile page from the GitHub API. Standard library only."""

import base64
import json
import os
import urllib.request
from collections import Counter
from datetime import date
from html import escape
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
USER = "Dvaghani"
WEEKS_SHOWN = 26
LANGUAGES_SHOWN = 5
TIMEOUT_SECONDS = 30

GROUND, LINE, TEXT, MUTED, ACCENT = "#21252b", "#3e4451", "#ffffff", "#b4bbc8", "#c778dd"
SHADES = ["#c778dd", "#61afef", "#98c379", "#e5c07b", "#e06c75", "#7f8899"]

QUERY = """query($login: String!) { user(login: $login) {
  contributionsCollection { contributionCalendar { totalContributions
    weeks { contributionDays { date contributionCount } } } }
  repositories(first: 100, ownerAffiliations: OWNER, isFork: false, privacy: PUBLIC) { totalCount
    nodes { languages(first: 20) { edges { size node { name } } } } } } }"""


def fetch(token: str) -> dict:
    request = urllib.request.Request(
        "https://api.github.com/graphql",
        data=json.dumps({"query": QUERY, "variables": {"login": USER}}).encode(),
        headers={"Authorization": f"Bearer {token}", "User-Agent": "profile-stats"},
    )
    with urllib.request.urlopen(request, timeout=TIMEOUT_SECONDS) as response:
        answer = json.load(response)
    if answer.get("errors"):
        raise RuntimeError(f"GitHub refused the query: {answer['errors']}")
    return answer["data"]["user"]


def longest_streak(days: list[int]) -> int:
    best = run = 0
    for count in days:
        run = run + 1 if count else 0
        best = max(best, run)
    return best


def language_shares(repositories: list[dict]) -> list[tuple[str, float]]:
    """The biggest languages in percent, the rest together as "Other"."""
    sizes = Counter()
    for repository in repositories:
        for edge in repository["languages"]["edges"]:
            sizes[edge["node"]["name"]] += edge["size"]
    total = sum(sizes.values())
    if not total:
        return []
    top = [(name, 100 * size / total) for name, size in sizes.most_common(LANGUAGES_SHOWN)]
    rest = 100 - sum(share for _, share in top)
    return [*top, ("Other", rest)] if len(sizes) > LANGUAGES_SHOWN else top


def text(x: float, y: float, value: str, size: int, fill: str = MUTED, weight: int = 400, anchor: str = "start") -> str:
    return f'<text x="{x:.1f}" y="{y:.1f}" font-size="{size}" fill="{fill}" font-weight="{weight}" text-anchor="{anchor}">{escape(value)}</text>'


def draw(user: dict, phone: bool) -> str:
    calendar = user["contributionsCollection"]["contributionCalendar"]
    days = [day for week in calendar["weeks"] for day in week["contributionDays"]]
    counts = [day["contributionCount"] for day in days]
    facts = [
        (f"{calendar['totalContributions']:,}", "contributions in a year"),
        (str(sum(count > 0 for count in counts)), "active days"),
        (str(longest_streak(counts)), "days longest streak"),
        (str(user["repositories"]["totalCount"]), "public repositories"),
    ]
    width, edge = (390, 20) if phone else (880, 40)
    inner = width - 2 * edge
    small = 13
    parts = []

    # The numbers: four in a row, on phones two by two.
    across = 2 if phone else 4
    for index, (value, label) in enumerate(facts):
        x = edge + index % across * inner / across
        y = 58 + index // across * 72
        parts += [text(x, y, value, 30, TEXT, 700), text(x, y + 23, label, 12 if phone else small)]
    top = 58 + (len(facts) // across - 1) * 72 + 64

    # One bar per week.
    weeks = calendar["weeks"][-WEEKS_SHOWN:]
    totals = [sum(day["contributionCount"] for day in week["contributionDays"]) for week in weeks]
    highest = max([*totals, 1])
    height, step = 110, inner / len(weeks)
    parts.append(text(edge, top, "Contributions per week", small, TEXT, 600))
    parts.append(text(width - edge, top, f"best week: {highest}", small, anchor="end"))
    base = top + 22 + height
    month = None
    for index, (week, total) in enumerate(zip(weeks, totals)):
        x = edge + index * step
        bar = max(total / highest * height, 2)
        parts.append(
            f'<rect x="{x:.1f}" y="{base - bar:.1f}" '
            f'width="{step * 0.72:.1f}" height="{bar:.1f}" fill="{ACCENT if total else LINE}"/>'
        )
        current = date.fromisoformat(week["contributionDays"][0]["date"]).strftime("%b")
        if current != month and index < len(weeks) - 1:
            # The first week may belong to a month that is almost over; its name would touch the next one.
            following = date.fromisoformat(weeks[index + 1]["contributionDays"][0]["date"]).strftime("%b")
            if month or current == following:
                parts.append(text(x, base + 20, current, 12))
            month = current
    top = base + 62

    # Languages: one bar, its legend below.
    parts.append(text(edge, top, "Languages in my public code", small, TEXT, 600))
    x = float(edge)
    shares = language_shares(user["repositories"]["nodes"])
    for (_, share), shade in zip(shares, SHADES):
        parts.append(f'<rect x="{x:.1f}" y="{top + 16}" width="{share / 100 * inner:.1f}" height="10" fill="{shade}"/>')
        x += share / 100 * inner
    across = 2 if phone else 3
    for index, ((name, share), shade) in enumerate(zip(shares, SHADES)):
        x = edge + index % across * inner / across
        y = top + 54 + index // across * 24
        parts.append(f'<rect x="{x:.1f}" y="{y - 10}" width="10" height="10" fill="{shade}"/>')
        parts.append(text(x + 18, y, f"{name} {share:.0f}%" if share >= 1 else f"{name} <1%", small))
    bottom = top + 54 + (len(shares) - 1) // across * 24 + 32

    font = base64.b64encode((ROOT / "tools/fira-code-subset.woff2").read_bytes()).decode()
    return (
        f'<svg xmlns="http://www.w3.org/2000/svg" width="{width}" height="{bottom}" viewBox="0 0 {width} {bottom}">'
        f'<style>@font-face{{font-family:"Fira Code";font-weight:300 700;src:url(data:font/woff2;base64,{font})}}'
        'text{font-family:"Fira Code",monospace}</style>'
        f'<rect width="{width}" height="{bottom}" fill="{GROUND}"/>{"".join(parts)}</svg>\n'
    )


def main() -> None:
    user = fetch(os.environ["GITHUB_TOKEN"])
    (ROOT / "assets/stats.svg").write_text(draw(user, phone=False), encoding="utf-8")
    (ROOT / "assets/stats-phone.svg").write_text(draw(user, phone=True), encoding="utf-8")


if __name__ == "__main__":
    main()
