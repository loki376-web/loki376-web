#!/usr/bin/env python3
"""Generate dark and light GitHub Stats SVG cards using the GitHub GraphQL API.

Uses only the Python standard library so it runs instantaneously in GitHub Actions
without third-party dependencies or external Vercel deployments.
"""

import html
import json
import os
import sys
import urllib.error
import urllib.request
from pathlib import Path

GRAPHQL_URL = "https://api.github.com/graphql"

QUERY = """
query($login: String!) {
  user(login: $login) {
    name
    login
    repositories(first: 100, ownerAffiliations: OWNER, privacy: PUBLIC) {
      totalCount
      nodes {
        stargazerCount
      }
    }
    contributionsCollection {
      totalCommitContributions
    }
    pullRequests(first: 1) {
      totalCount
    }
    issues(first: 1) {
      totalCount
    }
    repositoriesContributedTo(first: 1, contributionTypes: [COMMIT, ISSUE, PULL_REQUEST, REPOSITORY]) {
      totalCount
    }
  }
}
"""

THEMES = {
    "dark": {
        "bg": "#0D1117",
        "border": "#1E293B",
        "title": "#38BDF8",
        "text": "#CBD5E1",
        "num": "#F8FAFC",
        "icon": "#818CF8",
        "subtle": "#64748B",
    },
    "light": {
        "bg": "#FFFFFF",
        "border": "#E2E8F0",
        "title": "#0284C7",
        "text": "#334155",
        "num": "#0F172A",
        "icon": "#4F46E5",
        "subtle": "#64748B",
    },
}

ICONS = {
    "star": '<path fill-rule="evenodd" d="M8 .25a.75.75 0 01.673.418l1.882 3.815 4.21.612a.75.75 0 01.416 1.279l-3.046 2.97.719 4.192a.75.75 0 01-1.088.791L8 12.347l-3.766 1.98a.75.75 0 01-1.088-.79l.72-4.194L.818 6.374a.75.75 0 01.416-1.28l4.21-.611L7.327.668A.75.75 0 018 .25z"/>',
    "commit": '<path fill-rule="evenodd" d="M10.5 7.75a2.5 2.5 0 11-5 0 2.5 2.5 0 015 0zm1.43.75a4.002 4.002 0 01-7.86 0H.75a.75.75 0 110-1.5h3.32a4.001 4.001 0 017.86 0h3.32a.75.75 0 110 1.5h-3.32z"/>',
    "pr": '<path fill-rule="evenodd" d="M7.177 3.073L9.573.677A.25.25 0 0110 .854v4.792a.25.25 0 01-.427.177L7.177 3.427a.25.25 0 010-.354zM3.75 2.5a.75.75 0 100 1.5.75.75 0 000-1.5zm-2.25.75a2.25 2.25 0 113 2.122v5.256a2.251 2.251 0 11-1.5 0V5.372A2.25 2.25 0 011.5 3.25zM11 2.5h-1V4h1a1 1 0 011 1v5.628a2.251 2.251 0 101.5 0V5A2.5 2.5 0 0011 2.5zm1 10.25a.75.75 0 111.5 0 .75.75 0 01-1.5 0zM3.75 12a.75.75 0 100 1.5.75.75 0 000-1.5z"/>',
    "issue": '<path fill-rule="evenodd" d="M8 1.5a6.5 6.5 0 100 13 6.5 6.5 0 000-13zM0 8a8 8 0 1116 0A8 8 0 010 8zm9 3a1 1 0 11-2 0 1 1 0 012 0zm-.25-6.25a.75.75 0 00-1.5 0v3.5a.75.75 0 001.5 0v-3.5z"/>',
    "repo": '<path fill-rule="evenodd" d="M2 2.5A2.5 2.5 0 014.5 0h8.75a.75.75 0 01.75.75v12.5a.75.75 0 01-.75.75h-2.5a.75.75 0 110-1.5h1.75v-2h-8a1 1 0 00-.714 1.7.75.75 0 01-1.072 1.05A2.495 2.495 0 012 11.5v-9zm10.5-1V9h-8c-.356 0-.694.074-1 .208V2.5a1 1 0 011-1h8z"/>',
    "contrib": '<path fill-rule="evenodd" d="M1.75 2.5a.25.25 0 00-.25.25v10.5c0 .138.112.25.25.25h.94a.76.76 0 01.03-.03l6.077-6.078a1.75 1.75 0 012.412-.06L14.5 10.31V2.75a.25.25 0 00-.25-.25H1.75zm12.5 11H4.81l5.048-5.047a.25.25 0 01.344-.009l4.298 3.889v.917a.25.25 0 01-.25.25zm1.75-.25V2.75A1.75 1.75 0 0014.25 1H1.75A1.75 1.75 0 000 2.75v10.5C0 14.216.784 15 1.75 15h12.5A1.75 1.75 0 0016 13.25zM5.5 6a.5.5 0 11-1 0 .5.5 0 011 0zM7 6a2 2 0 11-4 0 2 2 0 014 0z"/>',
}


def fetch_stats(username: str, token: str) -> dict:
    payload = json.dumps({"query": QUERY, "variables": {"login": username}}).encode("utf-8")
    req = urllib.request.Request(
        GRAPHQL_URL,
        data=payload,
        headers={
            "Authorization": f"bearer {token}",
            "Content-Type": "application/json",
            "User-Agent": "loki376-web-stats-generator",
        },
        method="POST",
    )
    try:
        with urllib.request.urlopen(req, timeout=20) as resp:
            data = json.loads(resp.read().decode("utf-8"))
    except urllib.error.HTTPError as exc:
        body = exc.read().decode("utf-8", errors="replace")
        raise RuntimeError(f"GitHub GraphQL API failed (HTTP {exc.code}): {body}") from exc

    if "errors" in data:
        raise RuntimeError(f"GitHub GraphQL errors: {data['errors']}")

    user = data["data"]["user"]
    total_stars = sum(node["stargazerCount"] for node in (user["repositories"]["nodes"] or []))
    return {
        "display_name": user.get("name") or user["login"],
        "stars": total_stars,
        "commits": user["contributionsCollection"]["totalCommitContributions"],
        "prs": user["pullRequests"]["totalCount"],
        "issues": user["issues"]["totalCount"],
        "repos": user["repositories"]["totalCount"],
        "contributed": user["repositoriesContributedTo"]["totalCount"],
    }


def render_svg(stats: dict, theme_name: str) -> str:
    t = THEMES[theme_name]
    title = html.escape(f"{stats['display_name']}'s GitHub Stats")

    left_rows = [
        ("star", "Total Stars", stats["stars"]),
        ("commit", "Commits (1y)", stats["commits"]),
        ("pr", "Total PRs", stats["prs"]),
    ]
    right_rows = [
        ("issue", "Total Issues", stats["issues"]),
        ("repo", "Public Repos", stats["repos"]),
        ("contrib", "Contributed to", stats["contributed"]),
    ]

    def build_col(rows: list, x_offset: int) -> str:
        parts = []
        for idx, (icon_key, label, value) in enumerate(rows):
            y = 74 + idx * 36
            parts.append(
                f'<g transform="translate({x_offset}, {y})">'
                f'<svg x="0" y="-12" width="16" height="16" viewBox="0 0 16 16" fill="{t["icon"]}">'
                f'{ICONS[icon_key]}'
                f'</svg>'
                f'<text x="24" y="1" font-size="13" font-weight="500" fill="{t["text"]}">{html.escape(label)}:</text>'
                f'<text x="195" y="1" text-anchor="end" font-size="14" font-weight="700" fill="{t["num"]}">{value:,}</text>'
                f'</g>'
            )
        return "\n  ".join(parts)

    return f"""<svg xmlns="http://www.w3.org/2000/svg" width="495" height="195" viewBox="0 0 495 195" fill="none" role="img" aria-label="{title}">
  <style>
    .font {{ font-family: -apple-system, BlinkMacSystemFont, 'Segoe UI', Helvetica, Arial, sans-serif; }}
  </style>
  <rect x="0.5" y="0.5" width="494" height="194" rx="12" fill="{t['bg']}" stroke="{t['border']}" />
  <g class="font">
    <text x="26" y="38" font-size="18" font-weight="700" fill="{t['title']}">{title}</text>
    <line x1="26" y1="50" x2="469" y2="50" stroke="{t['border']}" stroke-width="1" />
    {build_col(left_rows, 26)}
    <line x1="247.5" y1="62" x2="247.5" y2="160" stroke="{t['border']}" stroke-width="1" />
    {build_col(right_rows, 274)}
    <text x="469" y="180" text-anchor="end" font-size="10" fill="{t['subtle']}">Updated daily via GitHub Actions</text>
  </g>
</svg>
"""


def main() -> int:
    username = os.environ.get("GITHUB_USERNAME", "loki376-web").strip()
    token = os.environ.get("GITHUB_TOKEN", "").strip()
    out_dir = Path(os.environ.get("OUTPUT_DIR", "dist"))

    if not token:
        print("Error: GITHUB_TOKEN environment variable is required", file=sys.stderr)
        return 1

    stats = fetch_stats(username, token)
    out_dir.mkdir(parents=True, exist_ok=True)
    for theme_name in THEMES:
        target = out_dir / f"github-stats-{theme_name}.svg"
        target.write_text(render_svg(stats, theme_name), encoding="utf-8")
        print(f"Generated {target}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
