"""Draws the stats card in assets/ from the GitHub API. Standard library only.

Run by .github/workflows/stats.yml. If the API fails, the script exits with an
error and the last good cards stay in place.
"""
import json
import math
import os
import pathlib
import urllib.request

LOGIN = "k08200"
HERE = pathlib.Path(__file__).resolve().parent
ASSETS = HERE.parent / "assets"
FONT = json.loads((HERE / "glyphs.json").read_text(encoding="utf-8"))
SUN_X, SUN_Y, RING = 1040, 196, 126
QUERY = """
query($login: String!, $elsewhere: String!) {
  user(login: $login) {
    contributionsCollection {
      totalCommitContributions
      totalPullRequestReviewContributions
    }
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
        "commits": activity["totalCommitContributions"],
        "reviews": activity["totalPullRequestReviewContributions"],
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


def write(text, x, y, size, color, centered=False):
    """Text as shapes, so the card looks the same on every computer."""
    scale = size / FONT["unitsPerEm"]
    if centered:
        x -= sum(FONT["glyphs"][letter][0] for letter in text) * size / 2
    parts = []
    for letter in text:
        advance, path = FONT["glyphs"][letter]
        parts.append(f'<path transform="translate({x:.1f} {y}) scale({scale:.5f} {-scale:.5f})" d="{path}"/>')
        x += advance * size
    return f'<g fill="{color}">{"".join(parts)}</g>'


def draw(stats, template, ink, wing, fold):
    grade, score = rank(stats)
    cells = [
        (64, 152, stats["commits"], "commits last year"),
        (400, 152, stats["prs"], "pull requests"),
        (768, 152, stats["issues"], "issues"),
        (64, 262, stats["elsewhere"], "merged into other projects"),
        (400, 262, stats["contributed"], "repos contributed to last year"),
        (768, 262, stats["stars"], "stars"),
    ]
    shapes = [write(compact(value), x, y, 64, "#fff") for x, y, value, _ in cells]
    shapes.append(write(grade, SUN_X, SUN_Y + 32, 90, ink, centered=True))
    # The ring fills clockwise from the top, and the paper plane marks the score.
    around = 2 * math.pi * RING
    turn = 360 * score / 100
    shapes.append(
        f'<g transform="rotate(-90 {SUN_X} {SUN_Y})" fill="none" stroke="#fff" stroke-width="10" stroke-linecap="round">'
        f'<circle cx="{SUN_X}" cy="{SUN_Y}" r="{RING}" stroke-opacity="0.28"/>'
        f'<circle cx="{SUN_X}" cy="{SUN_Y}" r="{RING}" stroke-dasharray="{around * score / 100:.1f} {around:.1f}"/></g>'
        f'<g transform="rotate({turn:.1f} {SUN_X} {SUN_Y}) translate({SUN_X + 8} {SUN_Y - RING}) scale(1.15)">'
        f'<path d="M26 0L-20-15L-9 0Z" fill="#fff"/><path d="M26 0L-20 15L-9 0Z" fill="{wing}"/>'
        f'<path d="M-9 0L-13 9L-3 4Z" fill="{fold}"/></g>'
    )
    label = f"GitHub grade {grade}. " + ", ".join(f"{compact(value)} {name}" for _, _, value, name in cells)
    return template.replace("{{LABEL}}", label).replace("{{NUMBERS}}", "\n".join(shapes))


if __name__ == "__main__":
    data = fetch(os.environ["GITHUB_TOKEN"])
    for time, *colors in (("day", "#5A2363", "#FFE3DC", "#E9AFAE"), ("night", "#1A2053", "#D7DDF6", "#A9B3DE")):
        template = (HERE / f"card-{time}.svg").read_text(encoding="utf-8")
        (ASSETS / f"grade-{time}.svg").write_text(draw(data, template, *colors), encoding="utf-8")
    print({**data, "rank": rank(data)})
