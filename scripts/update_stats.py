"""Draws assets/stats.svg from the GitHub API. Standard library only.

Run by .github/workflows/stats.yml. If the API fails, the script exits with an
error and the last good card stays in place.
"""
import json
import os
import pathlib
import urllib.request

LOGIN = "k08200"
OUT = pathlib.Path(__file__).resolve().parent.parent / "assets" / "stats.svg"
FONT = "-apple-system,BlinkMacSystemFont,'Segoe UI','Noto Sans',Helvetica,Arial,sans-serif"
QUERY = """
query($login: String!, $elsewhere: String!) {
  user(login: $login) {
    contributionsCollection { contributionCalendar { totalContributions } }
    pullRequests(states: MERGED) { totalCount }
  }
  search(query: $elsewhere, type: ISSUE, first: 1) { issueCount }
}
"""


def fetch(token):
    variables = {
        "login": LOGIN,
        "elsewhere": f"author:{LOGIN} is:pr is:merged -user:{LOGIN}",
    }
    request = urllib.request.Request(
        "https://api.github.com/graphql",
        data=json.dumps({"query": QUERY, "variables": variables}).encode(),
        headers={"Authorization": f"Bearer {token}", "User-Agent": LOGIN},
    )
    with urllib.request.urlopen(request, timeout=30) as response:
        body = json.load(response)
    if body.get("errors"):
        raise SystemExit(f"GitHub API error: {body['errors']}")
    user = body["data"]["user"]
    return (
        user["contributionsCollection"]["contributionCalendar"]["totalContributions"],
        user["pullRequests"]["totalCount"],
        body["data"]["search"]["issueCount"],
    )


def compact(number):
    if number < 1000:
        return str(number)
    return f"{number // 100 / 10:.1f}".removesuffix(".0") + "k"


def draw(contributions, merged, elsewhere):
    tiles = [
        (compact(contributions), "contributions in the last year"),
        (compact(merged), "pull requests merged"),
        (compact(elsewhere), "merged into other projects"),
    ]
    label = ", ".join(f"{value} {text}" for value, text in tiles)
    parts = [
        f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 1280 200" role="img" aria-label="{label}">',
        '<defs><linearGradient id="g" x1="0" y1="0" x2="1" y2="0.35">'
        '<stop offset="0" stop-color="#33256F"/><stop offset="0.55" stop-color="#7B3A8C"/>'
        '<stop offset="1" stop-color="#B8406F"/></linearGradient></defs>',
        '<rect width="1280" height="200" rx="24" fill="url(#g)"/>',
        f'<g font-family="{FONT}" fill="#fff" text-anchor="middle">',
    ]
    for index, (value, text) in enumerate(tiles):
        x = 213 + index * 427
        parts.append(f'<text x="{x}" y="108" font-size="72" font-weight="800">{value}</text>')
        parts.append(f'<text x="{x}" y="152" font-size="23" font-weight="500">{text}</text>')
    parts.append("</g>")
    parts += [f'<path d="M{x} 54v92" stroke="#fff" stroke-opacity="0.3" stroke-width="2"/>' for x in (427, 853)]
    parts.append("</svg>\n")
    return "\n".join(parts)


if __name__ == "__main__":
    OUT.write_text(draw(*fetch(os.environ["GITHUB_TOKEN"])), encoding="utf-8")
