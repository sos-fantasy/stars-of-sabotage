"""Tests for robots.txt, the sitemap, llms.txt, JSON-LD and the Markdown copies."""
import json
import re
import sys
import xml.etree.ElementTree as ET
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "pipeline"))
import agents  # noqa: E402
import site_build  # noqa: E402

META = {"season": 2026, "first_season": 1999, "latest_week": 2, "updated_at": "2026-09-22T11:00:00+00:00",
        "data_hash": "abc", "scoring_version": "2026.1", "weeks": [{"week": 1, "status": "final"}, {"week": 2, "status": "provisional"}]}
P_COLS = ["season", "player_id", "player_display_name", "position", "team", "g", "sabotage_pts"]
PLAYERS = [[2026, "00-0000001", "Low Passer", "QB", "ARI", 2, 101], [2026, "00-0000002", "High Passer", "QB", "ATL", 2, 1185],
           [2026, "00-0000003", "Full Back", "FB", "SF", 1, 9], [2025, "00-0000004", "Old Season", "QB", "NE", 17, 999],
           [2003, "00-0000005", "Two Halves", "RB", "NE", 9, 50], [2004, "00-0000005", "Two Halves", "RB", "NE", 7, 40],
           [2004, "00-0000006", "One Short", "WR", "NE", 15, 60]]
DEF = [[2026, "ARI", 2, 37, 49], [2026, "CHI", 2, 60, 63]]


@pytest.fixture(scope="module")
def site(tmp_path_factory):
    out = tmp_path_factory.mktemp("dist")
    (out / "data").mkdir()
    w = lambda n, o: (out / "data" / n).write_text(json.dumps(o))
    w("player-seasons.json", {"cols": P_COLS, "rows": PLAYERS})
    w("defense-seasons.json", {"cols": ["season", "team", "g", "points_allowed", "sabotage_pts"], "rows": DEF})
    w("projections.json", {"season": 2026, "week": 3, "generated": "2026-09-23T11:00+00:00", "games": [],
                           "players": [{"name": "High Passer", "pos": "QB", "team": "ATL", "opp": "NO", "proj": 57.4, "lo": 24.0, "hi": 90.0}],
                           "defenses": [{"team": "CHI", "opp": "GB", "proj": 33.2, "lo": 21.0, "hi": 42.0}]})
    w("depth.json", {"season": 2026, "week": 3, "generated": "2026-09-23T11:00+00:00", "teams": {"ATL": {"QB": [
        {"name": "High Passer", "start": False, "tag": {"status": "Out", "injury": "Back", "week": 3}},
        {"name": "Next Man", "start": True, "tag": {"status": "Questionable", "injury": "Knee", "week": 2}}]}}})
    # videos.json is left out on purpose: its Markdown copy must be skipped, not fail the build.
    site_build.build(out, noindex=False, boot={"meta": META, "seasons": []})
    return out


def test_robots_and_sitemap(site):
    robots = (site / "robots.txt").read_text()
    assert "Content-Signal: search=yes, ai-input=yes, ai-train=yes\n" in robots
    assert "Sitemap: https://starsofsabotage.com/sitemap.xml" in robots and "Disallow" not in robots
    ns = {"s": "http://www.sitemaps.org/schemas/sitemap/0.9"}
    locs = [e.text for e in ET.parse(site / "sitemap.xml").getroot().findall("s:url/s:loc", ns)]
    assert locs[0] == "https://starsofsabotage.com/" and "https://starsofsabotage.com/about.html" in locs
    assert not any("callback" in u for u in locs) and len(locs) == len(set(locs))
    # 1 to 3 played in 2026 (1 or 2 games each); 4 has 17 games; 5 has 9 + 7 = 16; 6 has 15, one short.
    pages, players = [[u for u in locs if ("player.html" in u) == want] for want in (False, True)]
    assert players == [f"https://starsofsabotage.com/player.html?id=00-000000{n}" for n in (1, 2, 3, 4, 5)]
    for u in pages:
        assert (site / (u.removeprefix(agents.BASE) or "index.html")).exists()


def test_llms_txt_shape_and_links(site):
    t = (site / "llms.txt").read_text()
    assert t.startswith("# Stars of Sabotage\n\n> ")
    assert re.findall(r"^## (.+)$", t, re.M) == ["Pages", "Data files", "Optional"]
    pages = t.split("## Pages")[1].split("## Data files")[0] + t.split("## Optional")[1]
    for u in re.findall(r"\]\((.+?)\)", pages):
        assert (site / u.removeprefix(agents.BASE)).exists(), u
    assert "video.html" in pages and "video.md" not in pages   # no data, so it links the page itself


def test_head_tags(site):
    for name in agents.PAGES:
        p = site / name
        if not p.exists():
            continue
        html = p.read_text()
        assert html.count('rel="canonical"') == 1 and f'<link rel="canonical" href="{agents.url(name)}">' in html
        graph = json.loads(re.search(r'<script type="application/ld\+json">(.+?)</script>', html).group(1))["@graph"]
        org = next(g for g in graph if g["@type"] == "Organization")
        assert org["email"] == agents.EMAIL and len(org["sameAs"]) == 4
        for link in ("about.html", "contact.html", "privacy.html", f"mailto:{agents.EMAIL}"):
            assert f'href="{link}"' in html
    home = (site / "index.html").read_text()
    assert '"@type":"Dataset"' in home and "scores-2026.json" in home
    # One static canonical would fold every player into a single page.
    assert 'rel="canonical"' not in (site / "player.html").read_text()


def test_www_redirects_to_the_canonical_host(site):
    """Search Console, December 2026: www answered with a second copy of every page."""
    ht = (site / ".htaccess").read_text()
    rule = f"RewriteRule ^ {agents.BASE.rstrip('/')}%{{REQUEST_URI}} [R=301,L]"
    assert ht.count(rule) == 1
    host = re.compile(re.search(r"RewriteCond %\{HTTP_HOST\} (\S+) \[NC\]", ht).group(1), re.I)
    assert host.search("www.starsofsabotage.com") and host.search("WWW.StarsOfSabotage.com:443")
    for other in ("starsofsabotage.com", "localhost", "www.example.com", "wwwxstarsofsabotage.com"):
        assert not host.search(other), other   # the bare domain must never match, or it would loop
    # The redirect runs before the Markdown rules, so www never answers with a copy.
    assert ht.index(rule) < ht.index("text/markdown [NC]")


def test_board_markdown_hand_computed(site):
    t = (site / "index.md").read_text()
    # 1,185 / 2 games = 592.5; 101 / 2 = 50.5
    assert "| 1 | [High Passer](https://starsofsabotage.com/player.html?id=00-0000002) | ATL | 2 | 1,185 | 592.5 |" in t
    assert "| 2 | [Low Passer](https://starsofsabotage.com/player.html?id=00-0000001) | ARI | 2 | 101 | 50.5 |" in t
    assert "Old Season" not in t and "through week 2 (provisional)" in t
    assert "## Running backs" in t and "Full Back" in t   # FB counts as RB
    assert "| 1 | CHI | 2 | 60 | 63 | 31.5 |" in t         # 63 / 2


def test_other_markdown(site):
    assert "| High Passer | ATL | NO | 57.4 | 24 to 90 |" in (site / "matchups.md").read_text()
    depth = (site / "depth.md").read_text()
    assert "Next Man (Questionable, Knee, week 2)" in depth and "High Passer" not in depth
    method = (site / "method.md").read_text()
    assert "| Sack taken | 5 |" in method and "| 35+ points allowed | 42 |" in method
    assert not (site / "video.md").exists()


def test_house_style(site):
    for f in [*site.glob("*.md"), site / "llms.txt", site / "about.html", site / "contact.html"]:
        assert "\u2014" not in f.read_text(), f.name
