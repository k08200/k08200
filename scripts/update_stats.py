"""Draws the stats cards in assets/ from the GitHub API. Standard library only.

Run by .github/workflows/stats.yml. If the API fails, the script exits with an
error and the last good cards stay in place.
"""
import json
import os
import pathlib
import urllib.request

LOGIN = "k08200"
ASSETS = pathlib.Path(__file__).resolve().parent.parent / "assets"
FONT = "-apple-system,BlinkMacSystemFont,'Segoe UI','Noto Sans',Helvetica,Arial,sans-serif"
QUERY = """
query($login: String!, $elsewhere: String!) {
  user(login: $login) {
    contributionsCollection {
      contributionCalendar { totalContributions }
      totalCommitContributions
      totalPullRequestReviewContributions
    }
    merged: pullRequests(states: MERGED) { totalCount }
    pullRequests { totalCount }
    issues { totalCount }
    followers { totalCount }
    repositoriesContributedTo(contributionTypes: [COMMIT, ISSUE, PULL_REQUEST, REPOSITORY]) { totalCount }
    repositories(first: 100, ownerAffiliations: OWNER, orderBy: {field: STARGAZERS, direction: DESC}) {
      nodes { stargazerCount }
    }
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
    activity = user["contributionsCollection"]
    return {
        "contributions": activity["contributionCalendar"]["totalContributions"],
        "commits": activity["totalCommitContributions"],
        "reviews": activity["totalPullRequestReviewContributions"],
        "merged": user["merged"]["totalCount"],
        "elsewhere": body["data"]["search"]["issueCount"],
        "prs": user["pullRequests"]["totalCount"],
        "issues": user["issues"]["totalCount"],
        "followers": user["followers"]["totalCount"],
        "contributed": user["repositoriesContributedTo"]["totalCount"],
        "stars": sum(repo["stargazerCount"] for repo in user["repositories"]["nodes"]),
    }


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


def rank(stats):
    """Grade and score (0-100), with the formula github-readme-stats uses."""
    def fast(value, median):
        return 1 - 2 ** (-value / median)

    def slow(value, median):
        return value / (value + median)

    score = (
        2 * fast(stats["commits"], 250)
        + 3 * fast(stats["prs"], 50)
        + fast(stats["issues"], 25)
        + fast(stats["reviews"], 2)
        + 4 * slow(stats["stars"], 50)
        + slow(stats["followers"], 10)
    ) / 12 * 100
    steps = [(1, "S"), (12.5, "A+"), (25, "A"), (37.5, "A-"), (50, "B+"), (62.5, "B"), (75, "B-"), (87.5, "C+")]
    return next((grade for limit, grade in steps if 100 - score <= limit), "C"), score


def draw_rank(stats, colors):
    background, border, title, text = colors
    rows = [
        ("Total Stars Earned:", stats["stars"]),
        ("Total Commits (last year):", stats["commits"]),
        ("Total PRs:", stats["prs"]),
        ("Total Issues:", stats["issues"]),
        ("Contributed to (last year):", stats["contributed"]),
    ]
    grade, score = rank(stats)
    label = f"Yongrean's GitHub Stats. Grade {grade}. " + ", ".join(f"{name} {compact(value)}" for name, value in rows)
    around = 2 * 3.14159 * 40
    parts = [
        f'<svg xmlns="http://www.w3.org/2000/svg" width="450" height="195" viewBox="0 0 450 195" role="img" aria-label="{label}">',
        f'<rect x="0.5" y="0.5" width="449" height="194" rx="4.5" fill="{background}" stroke="{border}"/>',
        f'<g font-family="{FONT}" font-weight="700" font-size="14" fill="{text}">',
        f'<text x="25" y="35" font-size="18" font-weight="600" fill="{title}">Yongrean\'s GitHub Stats</text>',
    ]
    for index, (name, value) in enumerate(rows):
        y = 68 + index * 25
        parts.append(f'<text x="25" y="{y}">{name}</text><text x="225" y="{y}">{compact(value)}</text>')
    parts += [
        f'<text x="355" y="118" font-size="24" font-weight="800" text-anchor="middle">{grade}</text>',
        "</g>",
        f'<g fill="none" stroke="{title}" stroke-width="6" stroke-linecap="round">',
        '<circle cx="355" cy="110" r="40" stroke-opacity="0.2"/>',
        f'<circle cx="355" cy="110" r="40" transform="rotate(-90 355 110)" stroke-dasharray="{around * score / 100:.1f} {around:.1f}"/>',
        "</g>",
        "</svg>\n",
    ]
    return "\n".join(parts)


if __name__ == "__main__":
    data = fetch(os.environ["GITHUB_TOKEN"])
    cards = {
        "stats.svg": draw(data["contributions"], data["merged"], data["elsewhere"]),
        "rank-day.svg": draw_rank(data, ("#FFFFFF", "#E4E2E2", "#2F80ED", "#434D58")),
        "rank-night.svg": draw_rank(data, ("#0D1117", "#30363D", "#58A6FF", "#C9D1D9")),
    }
    for name, card in cards.items():
        (ASSETS / name).write_text(card, encoding="utf-8")
    print({**data, "rank": rank(data)})
