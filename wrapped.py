"""Builds wrapped.svg, a year-in-review card. Run by the wrapped.yml workflow."""
import datetime
import html
import json
import os
import urllib.request

QUERY = """
query($login: String!, $from: DateTime!, $to: DateTime!) {
  user(login: $login) {
    contributionsCollection(from: $from, to: $to) {
      totalCommitContributions
      contributionCalendar { totalContributions weeks { contributionDays { date contributionCount } } }
    }
    repositories(first: 100, ownerAffiliations: OWNER, isFork: false, privacy: PUBLIC) {
      totalCount
      nodes { languages(first: 10) { edges { size node { name } } } }
    }
  }
}
"""


def fetch(login, year, token):
    body = {"query": QUERY, "variables": {"login": login, "from": f"{year}-01-01T00:00:00Z", "to": f"{year}-12-31T23:59:59Z"}}
    request = urllib.request.Request(
        "https://api.github.com/graphql",
        data=json.dumps(body).encode(),
        headers={"Authorization": f"Bearer {token}"},
    )
    with urllib.request.urlopen(request, timeout=30) as response:
        result = json.load(response)
    if "errors" in result:
        raise SystemExit(result["errors"])
    return result["data"]["user"]


def card(user, year):
    contributions = user["contributionsCollection"]
    calendar = contributions["contributionCalendar"]
    days = [d for week in calendar["weeks"] for d in week["contributionDays"]]

    best = run = 0
    for day in days:
        run = run + 1 if day["contributionCount"] else 0
        best = max(best, run)

    sizes = {}
    for repo in user["repositories"]["nodes"]:
        for edge in repo["languages"]["edges"]:
            name = edge["node"]["name"]
            sizes[name] = sizes.get(name, 0) + edge["size"]
    top = sorted(sizes, key=sizes.get, reverse=True)[:3]

    stats = [
        (calendar["totalContributions"], "contributions"),
        (contributions["totalCommitContributions"], "commits"),
        (best, "day best streak"),
        (user["repositories"]["totalCount"], "public repos"),
    ]
    tiles = "".join(
        f'<rect x="{24 + i * 196}" y="76" width="184" height="100" rx="12" fill="#161b22"/>'
        f'<text x="{116 + i * 196}" y="128" fill="#00C9FF" font-size="36" font-weight="700" text-anchor="middle">{value}</text>'
        f'<text x="{116 + i * 196}" y="156" fill="#c9d1d9" text-anchor="middle">{label}</text>'
        for i, (value, label) in enumerate(stats)
    )
    languages = html.escape("  •  ".join(top) or "No code yet")
    return (
        '<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 820 240" font-family="Segoe UI, Helvetica, Arial, sans-serif" font-size="16">'
        '<rect width="820" height="240" rx="16" fill="#0d1117"/>'
        f'<text x="24" y="46" fill="#f0f6fc" font-size="24" font-weight="700">🎁 {year} Wrapped</text>'
        f'{tiles}<text x="24" y="214" fill="#c9d1d9">Top languages: {languages}</text></svg>'
    )


if __name__ == "__main__":
    today = datetime.date.today()
    year = today.year - 1 if today.month == 1 else today.year  # January shows the finished year
    user = fetch(os.environ["LOGIN"], year, os.environ["GITHUB_TOKEN"])
    with open("wrapped.svg", "w", encoding="utf-8") as out:
        out.write(card(user, year))
