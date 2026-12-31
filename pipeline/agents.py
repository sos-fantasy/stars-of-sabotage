"""Files that help search engines and AI agents read the site.

    robots.txt     crawl rules, AI-use preferences, sitemap address
    sitemap.xml    every page worth indexing, players included
    llms.txt       what the site is, its pages, and where the data files are
    <page>.md      Markdown copies, served when a client asks for text/markdown
    JSON-LD        organization, website, page and dataset records in each page's head

The Markdown copies of the data pages carry the current season's numbers, which
the HTML pages only show after their scripts run. They are rebuilt on every
pipeline run from the same JSON files the pages read.
"""
from __future__ import annotations

import json
import re
from html import escape
from pathlib import Path
from urllib.parse import quote

BASE = "https://starsofsabotage.com/"
MIN_CAREER_GAMES = 16   # sitemap cutoff for players with no game this season (owner, December 30, 2026)
EMAIL = "starsofsabotage@gmail.com"
SOCIAL = ["https://www.instagram.com/starsofsabotage/", "https://www.facebook.com/starsofsabotage",
          "https://x.com/starsofsabotage", "https://www.pinterest.com/starsofsabotage/"]
SUMMARY = ("Free, ad-free stats site that ranks NFL players and team defenses by Sabotage points, a fantasy football "
           "scoring system where bad plays score. Covers every regular season from 1999 to now.")

# file -> (short name, description, numbers change with the data)
PAGES = {
    "index.html": ("Leaderboard", "NFL players and defenses ranked by Sabotage points: incompletions, sacks, turnovers, "
                   "missed kicks and points allowed, by week or season since 1999.", True),
    "compare.html": ("Compare", "Put up to four NFL players side by side in Sabotage points, for one season or whole careers.", True),
    "defenses.html": ("Defenses", "Every NFL team defense ranked by Sabotage points from points allowed, by season and week.", True),
    "video.html": ("Video", "The worst NFL plays of each week on video, with the players who scored the most Sabotage points.", True),
    "matchups.html": ("Matchups", "This week's projected Sabotage points for NFL starters and defenses, with a likely range, "
                      "weather, and last week's projections checked against results.", True),
    "depth.html": ("Depth Charts", "NFL starters at quarterback, running back, receiver, tight end and kicker for all 32 "
                   "teams, with injury designations.", True),
    "super-stars.html": ("Super Stars", "The worst single game and single season since 1999 for every stat Sabotage scores.", True),
    "method.html": ("Scoring", "The full Sabotage scoring table, how each stat is counted, where the data comes from, and "
                    "how projections work.", False),
    "improvements.html": ("Projection review", "The five biggest projection misses each week, what drove them, and what gets "
                          "tested next.", True),
    "about.html": ("About", "What Stars of Sabotage is, who runs it, and where its numbers come from.", False),
    "contact.html": ("Contact", "How to reach Stars of Sabotage by email or social media.", False),
    "privacy.html": ("Privacy policy", "What starsofsabotage.com collects, how its social accounts post, and how to ask "
                     "questions.", False),
}
PROSE = ("super-stars.html", "method.html", "about.html", "contact.html", "privacy.html")   # Markdown made from the HTML
DATA_MD = ("index.html", "defenses.html", "matchups.html", "depth.html", "video.html")      # Markdown made from the data
POS = (("QB", "Quarterbacks"), ("RB", "Running backs"), ("WR", "Wide receivers"), ("TE", "Tight ends"), ("K", "Kickers"))


def url(name: str) -> str:
    return BASE + ("" if name == "index.html" else name)


def md_name(name: str) -> str:
    return name.removesuffix(".html") + ".md"


# ---------- page head ----------
def json_ld(name: str, title: str, meta: dict | None = None) -> str:
    org, site, page = BASE + "#organization", BASE + "#website", url(name) + "#page"
    label, desc, _ = PAGES[name]
    kind = {"about.html": "AboutPage", "contact.html": "ContactPage"}.get(name, "WebPage")
    graph = [
        {"@type": "Organization", "@id": org, "name": "Stars of Sabotage", "url": BASE,
         "description": SUMMARY, "logo": BASE + "assets/whoopsie-sm.png", "image": BASE + "assets/og-image.jpg",
         "email": EMAIL, "sameAs": SOCIAL,
         "contactPoint": {"@type": "ContactPoint", "contactType": "customer support", "email": EMAIL,
                          "url": url("contact.html"), "availableLanguage": "English"},
         "parentOrganization": {"@type": "Organization", "name": "Sudden Works LLC"}},
        {"@type": "WebSite", "@id": site, "url": BASE, "name": "Stars of Sabotage", "inLanguage": "en-US",
         "publisher": {"@id": org}},
        {"@type": kind, "@id": page, "url": url(name), "name": title, "description": desc, "inLanguage": "en-US",
         "isPartOf": {"@id": site}, "about": {"@id": org}},
    ]
    if name == "index.html":
        season = (meta or {}).get("season")
        first = (meta or {}).get("first_season", 1999)
        data = {"@type": "Dataset", "@id": BASE + "#dataset", "name": "Sabotage fantasy football scores",
                "description": "Weekly Sabotage points for NFL players and team defenses, with the event counts behind "
                               "them, computed from nflverse data.",
                "url": BASE, "creator": {"@id": org}, "isAccessibleForFree": True,
                "isBasedOn": "https://github.com/nflverse/nflverse-data",
                "creditText": "Statistics from nflverse, CC BY 4.0. Scores computed by Stars of Sabotage."}
        if season:
            data["temporalCoverage"] = f"{first}/{season}"
            data["distribution"] = [
                {"@type": "DataDownload", "name": f"{season} {what}", "encodingFormat": "application/json",
                 "contentUrl": f"{BASE}data/{f}-{season}.json"}
                for f, what in (("scores", "player scores by week"), ("defense", "defense scores by week"))]
        if (meta or {}).get("updated_at"):
            data["dateModified"] = meta["updated_at"]
        graph.append(data)
    else:
        graph.append({"@type": "BreadcrumbList", "itemListElement": [
            {"@type": "ListItem", "position": 1, "name": "Leaderboard", "item": BASE},
            {"@type": "ListItem", "position": 2, "name": label, "item": url(name)}]})
    body = json.dumps({"@context": "https://schema.org", "@graph": graph}, separators=(",", ":"), ensure_ascii=False)
    return f'<script type="application/ld+json">{body.replace("</", "<\\/")}</script>\n'


def head_tags(name: str, title: str, meta: dict | None = None) -> str:
    """Canonical address, Markdown copy and JSON-LD. Empty for pages not in PAGES:
    player.html sets its own canonical per player in player.js."""
    if name not in PAGES:
        return ""
    alt = (f'<link rel="alternate" type="text/markdown" href="{BASE}{md_name(name)}">\n'
           if name in PROSE + DATA_MD else "")
    return (f'<link rel="canonical" href="{url(name)}">\n<meta property="og:url" content="{url(name)}">\n'
            f'{alt}{json_ld(name, title, meta)}')


# ---------- robots, sitemap, llms.txt ----------
def robots() -> str:
    return f"""# {BASE}
# Content-Signal vocabulary: https://contentsignals.org
#   search    show pages in search results
#   ai-input  use pages to answer a question
#   ai-train  train or fine-tune AI models
User-agent: *
Content-Signal: search=yes, ai-input=yes, ai-train=yes
Allow: /

Sitemap: {BASE}sitemap.xml
"""


def sitemap_players(seasons, season: int | None) -> list[str]:
    """Ids of the players worth a sitemap line: everyone with a game this season, plus
    anyone with MIN_CAREER_GAMES or more since 1999. The rest keep their pages, unlisted."""
    games = {}
    for r in seasons:
        games[r["player_id"]] = games.get(r["player_id"], 0) + r["g"]
    current = {r["player_id"] for r in seasons if r["season"] == season}
    return sorted(p for p, g in games.items() if p in current or g >= MIN_CAREER_GAMES)


def sitemap(names, meta: dict | None = None, players=()) -> str:
    day = ((meta or {}).get("updated_at") or "")[:10]
    rows = "".join(f"  <url><loc>{escape(url(n))}</loc>{f'<lastmod>{day}</lastmod>' if day and PAGES[n][2] else ''}</url>\n"
                   for n in names)
    # No lastmod on players: a build date would claim changes most of those pages did not have.
    rows += "".join(f"  <url><loc>{BASE}player.html?id={quote(p)}</loc></url>\n" for p in players)
    return ('<?xml version="1.0" encoding="UTF-8"?>\n<urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9">\n'
            f"{rows}</urlset>\n")


def llms(names, md, season: int | None) -> str:
    def line(n):
        return f"- [{PAGES[n][0]}]({BASE + md_name(n) if n in md else url(n)}): {PAGES[n][1]}"
    main = "\n".join(line(n) for n in names if n not in ("about.html", "contact.html", "privacy.html"))
    rest = "\n".join(line(n) for n in names if n in ("about.html", "contact.html", "privacy.html"))
    s = season or "YYYY"
    return f"""# Stars of Sabotage

> {SUMMARY}

Bad plays add points, so a high total usually means a rough day. Points come from incompletions, sacks taken, fumbles, interceptions, pick sixes, missed kicks and points allowed, plus carries and catches. A week's scores are provisional until 10 AM Eastern on the Thursday after its last game, when NFL stat corrections are in.

Scores are computed by Stars of Sabotage from nflverse data (CC BY 4.0) and are not official NFL statistics. Contact: {EMAIL}

## Pages

{main}

## Data files

JSON, free to read. Files with `cols` and `rows` list the column names once, then one array per row.

- [Season index]({BASE}data/seasons.json): every season on file, with its latest week and status
- [Player scores by week]({BASE}data/scores-{s}.json): event counts and points per player per week; change the year for any season from 1999
- [Defense scores by week]({BASE}data/defense-{s}.json): points allowed and Sabotage points per team per week
- [Player season totals]({BASE}data/player-seasons.json): one row per player per season
- [Player index]({BASE}data/search.json): names, positions and ids; a player's page is `{BASE}player.html?id=ID` and his data is `{BASE}data/players/ID.json`
- [Projections]({BASE}data/projections.json): projected points and likely range for the coming week

## Optional

{rest}
"""


# ---------- Markdown copies ----------
def html_to_md(html: str) -> str:
    """Markdown for a finished page: its <main>, with links made absolute."""
    from bs4 import BeautifulSoup
    from markdownify import MarkdownConverter
    main = BeautifulSoup(html, "html.parser").find("main")
    for t in main.select("script, style, picture, svg, button"):
        t.decompose()
    for t in main.select(".worth, .tm, .when, .badge, .rec-stat small"):   # spaced by CSS on the page
        t.insert_before(" ")
    for a in main.find_all("a", href=True):
        h = a["href"]
        if not re.match(r"[a-z]+:", h) and not h.startswith("#"):
            a["href"] = BASE + h.removeprefix("./")
    text = MarkdownConverter(heading_style="ATX", bullets="-").convert_soup(main)
    return re.sub(r"\n{3,}", "\n\n", re.sub(r"[ \t]+\n", "\n", text)).strip() + "\n"


def _table(head: list[str], rows: list[list]) -> str:
    cell = lambda v: ("" if v is None else f"{v:,}" if isinstance(v, int) else str(v)).replace("|", "\\|")
    # Text columns (first row holds a string) align left, numbers right.
    align = ["---" if not rows or isinstance(rows[0][i], str) else "---:" for i in range(len(head))]
    return "\n".join("| " + " | ".join(r) + " |" for r in [head, align, *[[cell(v) for v in row] for row in rows]])


def _objs(d: dict | None) -> list[dict]:
    return [dict(zip(d["cols"], r)) for r in d["rows"]] if d else []


def _ranked(rows, key):
    return sorted(rows, key=lambda r: (-r[key], r.get("player_display_name") or r.get("name") or r.get("team")))


def status_line(meta: dict) -> str:
    wk = next((w for w in meta["weeks"] if w["week"] == meta["latest_week"]), None)
    done = f", through week {wk['week']} ({wk['status'].replace('_', ' ')})" if wk else ""
    return f"{meta['season']} season{done}. Data last changed {meta['updated_at'][:10]}."


FOOT = (f"\n\n---\n\nStats from [nflverse](https://github.com/nflverse/nflverse-data), CC BY 4.0. Scores computed by "
        f"[Stars of Sabotage]({BASE}), not official. Scoring rules: {BASE}method.md. All pages: {BASE}llms.txt\n")


def board_md(meta, players, defenses) -> str:
    rows = [p for p in players if p["season"] == meta["season"]]
    out = [f"# Stars of Sabotage leaderboard\n\n{SUMMARY}\n\n{status_line(meta)} Top 10 at each position by total Sabotage points."]
    for pos, label in POS:
        top = _ranked([p for p in rows if ("RB" if p["position"] == "FB" else p["position"]) == pos], "sabotage_pts")[:10]
        if top:
            out.append(f"## {label}\n\n" + _table(
                ["Rank", "Player", "Team", "Games", "Sabotage points", "Per game"],
                [[i, f"[{p['player_display_name']}]({BASE}player.html?id={p['player_id']})", p["team"], p["g"],
                  p["sabotage_pts"], f"{p['sabotage_pts'] / p['g']:.1f}"] for i, p in enumerate(top, 1)]))
    top = _ranked([d for d in defenses if d["season"] == meta["season"]], "sabotage_pts")[:10]
    if top:
        out.append("## Defenses\n\n" + _def_table(top))
    return "\n\n".join(out) + FOOT


def _def_table(rows) -> str:
    return _table(["Rank", "Team", "Games", "Points allowed", "Sabotage points", "Per game"],
                  [[i, d["team"], d["g"], d["points_allowed"], d["sabotage_pts"], f"{d['sabotage_pts'] / d['g']:.1f}"]
                   for i, d in enumerate(rows, 1)])


def defenses_md(meta, defenses) -> str:
    rows = _ranked([d for d in defenses if d["season"] == meta["season"]], "sabotage_pts")
    return (f"# Defenses\n\n{PAGES['defenses.html'][1]}\n\n{status_line(meta)} Points allowed follow Yahoo's rule, so they "
            f"can be lower than the final score.\n\n" + _def_table(rows) + FOOT)


def matchups_md(proj) -> str:
    out = [f"# Matchups\n\nProjected Sabotage points for week {proj['week']} of {proj['season']}, if the player plays. The likely "
           f"range is the 10th to 90th percentile. Generated {proj['generated'][:10]}."]
    head = ["Player", "Team", "Opponent", "Projected", "Likely range"]
    span = lambda p: f"{p['lo']:.0f} to {p['hi']:.0f}"
    for pos, label in POS:
        top = _ranked([p for p in proj["players"] if ("RB" if p["pos"] == "FB" else p["pos"]) == pos], "proj")[:10]
        if top:
            out.append(f"## {label}\n\n" + _table(head, [[p["name"], p["team"], p["opp"], f"{p['proj']:.1f}", span(p)] for p in top]))
    top = _ranked(proj["defenses"], "proj")[:10]
    if top:
        out.append("## Defenses\n\n" + _table(head[1:], [[p["team"], p["opp"], f"{p['proj']:.1f}", span(p)] for p in top]))
    return "\n\n".join(out) + FOOT


def depth_md(depth) -> str:
    def who(p):
        t = p.get("tag") or {}
        note = ", ".join(x for x in (t.get("status"), t.get("injury")) if x)
        wk = f", week {t['week']}" if note and t.get("week") and t["week"] != depth["week"] else ""
        return p["name"] + (f" ({note}{wk})" if note else "")
    rows = [[team] + ["; ".join(who(p) for p in t.get(pos, []) if p.get("start")) or "not listed" for pos, _ in POS]
            for team, t in sorted(depth["teams"].items())]
    return (f"# Depth Charts\n\nStarters for week {depth['week']} of {depth['season']}, with injury status in parentheses. "
            f"Generated {depth['generated'][:10]}.\n\n" + _table(["Team"] + [p for p, _ in POS], rows) + FOOT)


def video_md(vids) -> str:
    rows = sorted(vids["videos"], key=lambda v: (-v["season"], -v["week"]))
    return (f"# Worst plays of the week\n\nThe worst NFL plays of each week on video. Videos are hosted on YouTube and made by their channels, "
            "not by Stars of Sabotage.\n\n"
            + "\n".join(f"- {v['season']} week {v['week']}: [{v['title'] or 'Watch'}](https://www.youtube.com/watch?v={v['id']})"
                        for v in rows) + FOOT)


def write(out: Path, meta: dict | None) -> list[str]:
    """Write every agent file into the built site. A Markdown page whose data is
    missing or unreadable is skipped, so the score update always publishes."""
    data = out / "data"
    read = lambda n: json.loads((data / n).read_text())
    makers = {
        "index.html": lambda: board_md(meta, _objs(read("player-seasons.json")), _objs(read("defense-seasons.json"))),
        "defenses.html": lambda: defenses_md(meta, _objs(read("defense-seasons.json"))),
        "matchups.html": lambda: matchups_md(read("projections.json")),
        "depth.html": lambda: depth_md(read("depth.json")),
        "video.html": lambda: video_md(read("videos.json")),
        **{n: (lambda n=n: html_to_md((out / n).read_text())) for n in PROSE},
    }
    names = [n for n in PAGES if (out / n).exists()]
    md = []
    for n in names:
        if n not in makers:
            continue
        try:
            (out / md_name(n)).write_text(makers[n]())
            md.append(n)
        except Exception as e:
            print(f"[agents] {md_name(n)} skipped: {e!r}")
    (out / "robots.txt").write_text(robots())
    try:
        players = sitemap_players(_objs(read("player-seasons.json")), (meta or {}).get("season"))
    except Exception as e:
        players = []
        print(f"[agents] sitemap players skipped: {e!r}")
    (out / "sitemap.xml").write_text(sitemap(names, meta, players))
    (out / "llms.txt").write_text(llms(names, md, (meta or {}).get("season")))
    return md
