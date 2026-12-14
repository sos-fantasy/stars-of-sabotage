"""Nightly team usage cards: one team a night, three cards (owner, November 15, 2026).

5 PM ET running backs, rushing attempts by week; 7 PM wide receivers, targets by week;
9 PM tight ends, targets by week. Teams rotate in alphabetical order of nickname
(49ers, Bears, Bengals, ...), one team per night, then start over.

The data and the player choice match the site's Depth Chart page (site/assets/depth.js,
usageCharts): data/depth.json, per team `games` (weeks played, byes left out) and
`usage[player_id]` rows [week, carries, targets, snap %, Sabotage points, played]. The
top 4 players at the position by season total, drawn in depth chart order, colored with
the site's validated chart slots. A bye is left off the axis, as on the site, and named
in the subtitle.
"""
from __future__ import annotations

import json
import sys
from datetime import date
from html import escape
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from stories import NICK  # noqa: E402

from top7 import CardError  # noqa: E402

KINDS = {  # pos: (hour ET, usage index, plural noun, singular noun, title words)
    "RB": (17, 1, "carries", "carry", ("RUNNING BACKS", "RUSHING ATTEMPTS")),
    "WR": (19, 2, "targets", "target", ("WIDE RECEIVERS", "TARGETS")),
    "TE": (21, 2, "targets", "target", ("TIGHT ENDS", "TARGETS")),
}
COLORS = ["#3987e5", "#d95926", "#199e70", "#c98500"]  # site --s1..--s4, validated on #15140f
SITE = "https://starsofsabotage.com"
# Trim levels, tried in order until the card fits: 1 drops the "more players" note, 2 the mascot,
# 3 the legend (the table repeats each player's color dot and name). Level 3 added Dec 14, 2026:
# team-rb-2026-12-12-WAS ran 36 px over at level 2 (3-line "COMMANDERS RUNNING BACKS" headline
# plus a 2-line legend) and failed every run for 12 hours.
TRIMS = (0, 1, 2, 3)


def rotation(team_codes) -> list[str]:
    """Team codes in nickname order: 49ers, Bears, Bengals, Bills, ..."""
    return sorted(team_codes, key=lambda t: NICK.get(t, t))


def team_for(day: date, start: date, order: list[str]) -> str:
    return order[(day - start).days % len(order)]


def build(depth: dict, team: str, pos: str, day: date, season: int) -> dict:
    hour, i, plural, single, words = KINDS[pos]
    T = depth["teams"].get(team)
    if not T:
        raise CardError(f"{team}: missing from depth.json")
    xs = T.get("games") or []
    if not xs:
        raise CardError(f"{team}: no games played yet")
    U = T.get("usage") or {}
    ps = [e for e in T.get(pos, []) if U.get(e["id"]) and any(g[i] is not None for g in U[e["id"]])]
    total = lambda e: sum(g[i] or 0 for g in U[e["id"]])  # noqa: E731
    top = sorted(sorted(ps, key=total, reverse=True)[:4], key=lambda e: e["rank"])
    if not top or not any(total(e) for e in top):
        raise CardError(f"{team} {pos}: no usage to chart")
    byes = [w for w in range(1, max(xs) + 1) if w not in xs]
    rows = []
    for k, e in enumerate(top):
        vals = [g[i] or 0 for g in U[e["id"]]]
        last3 = vals[-3:]
        rows.append({"name": e["name"], "color": COLORS[k], "vals": vals, "total": sum(vals),
                     "last3": round(sum(last3) / len(last3), 1), "last": vals[-1], "rank": e["rank"]})
    nick = NICK.get(team, team)
    lead = max(rows, key=lambda r: r["total"])
    card = {
        "id": f"team-{pos.lower()}-{day.isoformat()}-{team}", "type": "team", "pos": pos, "team": team,
        "nick": nick, "season": season, "week": depth.get("week") or max(xs), "weeks": xs, "byes": byes,
        "rows": rows, "status": "provisional", "words": words, "plural": plural, "single": single,
        "lead": lead, "left": len(ps) - len(top),
        "link": f"{SITE}/depth.html?team={team}",
    }
    return card


def _n(v: float | int, single: str, plural: str) -> str:
    v = int(v) if float(v).is_integer() else v
    return f"{v} {single if v == 1 else plural}"


def captions(card: dict) -> dict:
    nick, pos_words, unit = card["nick"], card["words"][0].lower(), card["words"][1].lower()
    lead, single, plural = card["lead"], card["single"], card["plural"]
    weeks = card["weeks"]
    last_wk = weeks[-1]
    hot = max(card["rows"], key=lambda r: r["last"])
    who = "He" if hot is lead else hot["name"]
    line = (f"{lead['name']} leads the {nick} {pos_words} with {_n(lead['total'], single, plural)} "
            f"in {len(weeks)} games. {who} had {_n(hot['last'], single, plural)} in week {last_wk}, the team's last game.")
    bye = f" Bye: week {', '.join(map(str, card['byes']))}." if card["byes"] else ""
    mid = f"{nick} {pos_words}, {unit} by week, {card['season']} season.{bye}"
    alt_rows = "; ".join(f"{r['name']}: {r['total']} total, " + ", ".join(
        f"week {w} {v}" for w, v in zip(weeks, r["vals"])) for r in card["rows"])
    pin = {
        # Keyword first (owner, Dec 1, 2026): team, position, stat, season, then the leader.
        "title": (lambda t: t if len(t) <= 100 else t.split(",")[0])(
            f"{nick} {pos_words[:-1]} {plural} by week {card['season']}, {lead['name']} {_n(lead['total'], single, plural)}"),
        "description": f"{line} {mid} {nick} depth chart, snap counts and fantasy football usage for every NFL team "
                       f"at starsofsabotage.com.",
        "link": card["link"],
        "alt_text": f"Line chart of {nick} {pos_words} {unit} by week. {alt_rows}.",
    }
    return {
        "instagram": f"{line}\n\n{mid}\n\nEvery team's depth chart at starsofsabotage.com (link in bio).\n\n#fantasyfootball #{nick.lower()}",
        "facebook": f"{line}\n\n{mid}\n\nFull depth chart: {card['link']}",
        "pinterest": json.dumps(pin, ensure_ascii=False, indent=1),
    }


def _chart_svg(card: dict, w: int = 936, h: int = 470) -> str:
    xs = card["weeks"]
    top = max(max(r["vals"]) for r in card["rows"])
    step = 5 if top <= 25 else 10
    ymax = max(step * 2, -(-top // step) * step)
    L, R, Tp, B = 64, 24, 20, 56
    pw, ph = w - L - R, h - Tp - B
    X = lambda j: L + (pw * j / (len(xs) - 1) if len(xs) > 1 else pw / 2)  # noqa: E731
    Y = lambda v: Tp + ph - ph * v / ymax  # noqa: E731
    out = [f'<svg xmlns="http://www.w3.org/2000/svg" width="{w}" height="{h}" viewBox="0 0 {w} {h}">']
    for v in range(0, ymax + 1, step):
        out.append(f'<line x1="{L}" x2="{w - R}" y1="{Y(v):.1f}" y2="{Y(v):.1f}" stroke="#2f2c24" stroke-width="2"/>'
                   f'<text x="{L - 14}" y="{Y(v) + 7:.1f}" text-anchor="end" fill="#8a8272" font-size="20">{v}</text>')
    for j, wk in enumerate(xs):
        out.append(f'<text x="{X(j):.1f}" y="{h - 18}" text-anchor="middle" fill="#8a8272" font-size="20">{wk}</text>')
    for r in reversed(card["rows"]):  # first player drawn last, on top
        pts = " ".join(f"{X(j):.1f},{Y(v):.1f}" for j, v in enumerate(r["vals"]))
        out.append(f'<polyline points="{pts}" fill="none" stroke="{r["color"]}" stroke-width="5" stroke-linejoin="round"/>')
        out += [f'<circle cx="{X(j):.1f}" cy="{Y(v):.1f}" r="7" fill="{r["color"]}" stroke="#15140f" stroke-width="2"/>'
                for j, v in enumerate(r["vals"])]
    out.append("</svg>")
    return "".join(out)


def card_html(card: dict, trim: int = 0) -> str:
    from card_html import _u, sub_html  # same fonts, footer and asset paths as the top 7 cards

    a, b = card["words"]
    weeks = card["weeks"]
    sub = f"{card['season']} SEASON · WEEKS {weeks[0]} TO {weeks[-1]}" + (
        f" · BYE: WEEK {', '.join(map(str, card['byes']))}" if card["byes"] else "")
    legend = "" if trim >= 3 else "".join(f'<span><i style="background:{r["color"]}"></i>{escape(r["name"])}</span>' for r in card["rows"])
    unit = card["plural"].upper()
    body = "".join(
        f'<tr><td><i style="background:{r["color"]}"></i>{escape(r["name"])}</td><td>{r["total"]}</td>'
        f'<td>{r["last3"]:g}</td><td>{r["last"]}</td></tr>' for r in card["rows"])
    note = ("" if trim >= 1 or card["left"] <= 0 else
            f'<p class="note">{card["left"]} more {"player" if card["left"] == 1 else "players"} with fewer {card["plural"]} not shown.</p>')
    mascot = "" if trim >= 2 else f'<img class="mascot" src="{_u("whoopsie.webp")}" alt="">'
    return f"""<!doctype html><html lang="en"><head><meta charset="utf-8"><title>{escape(card['id'])}</title>
<style>
@font-face{{font-family:Anton;src:url("{_u('fonts/anton-latin-400-normal.woff2')}") format("woff2")}}
@font-face{{font-family:"JetBrains Mono";font-weight:400;src:url("{_u('fonts/jetbrains-mono-latin-400-normal.woff2')}") format("woff2")}}
@font-face{{font-family:"JetBrains Mono";font-weight:700;src:url("{_u('fonts/jetbrains-mono-latin-700-normal.woff2')}") format("woff2")}}
*{{box-sizing:border-box}} body{{margin:0}}
.card{{width:1080px;height:1350px;background:#15140f;color:#ece6d8;font-family:"JetBrains Mono",monospace;display:flex;flex-direction:column;overflow:hidden}}
.bar0{{height:18px;background:#b8421f;flex:none}}
.head{{padding:40px 72px 0;display:flex;justify-content:space-between;align-items:flex-end;gap:24px}}
.eb{{font-size:24px;letter-spacing:6px;color:#f2b705;font-weight:700}} .sub{{font-size:20px;letter-spacing:2px;color:#a39b8a;margin-top:12px}}
h1{{margin:18px 0 0;font-family:Anton,Impact,sans-serif;font-weight:400;font-size:84px;line-height:.94;text-transform:uppercase}} h1 span{{color:#f2b705}}
.mascot{{width:150px;height:167px;flex:none}}
.legend{{margin:26px 72px 0;display:flex;flex-wrap:wrap;gap:10px 28px;font-size:22px}}
.legend span,td:first-child{{white-space:nowrap}} .legend i,td i{{display:inline-block;width:18px;height:18px;border-radius:50%;margin-right:10px;vertical-align:-2px}}
.chart{{margin:14px 72px 0}}
table{{margin:6px 72px 0;border-collapse:collapse;font-size:22px;width:936px}}
th{{text-align:right;font-size:16px;letter-spacing:3px;color:#f2b705;font-weight:700;padding:0 0 8px;border-bottom:3px solid #f2b705}}
th:first-child,td:first-child{{text-align:left}} td{{text-align:right;padding:9px 0;border-bottom:2px solid #3a372d}}
td:not(:first-child){{font-family:Anton,Impact,sans-serif;font-size:32px}}
.note{{margin:12px 72px 0;font-size:18px;color:#a39b8a}} .grow{{flex:1}}
.foot{{flex:none;background:#0d0c09;border-top:6px solid #b8421f;padding:18px 72px;display:flex;justify-content:space-between;align-items:center;font-size:18px}}
.brand{{display:flex;align-items:center;gap:16px}} .brand img{{width:58px;height:65px}}
.word{{font-family:Anton,Impact,sans-serif;font-size:34px;line-height:1;text-transform:uppercase}} .word span{{color:#f2b705}}
.url{{font-size:16px;letter-spacing:3px;color:#a39b8a;margin-top:4px}} .legal{{text-align:right;color:#a39b8a;line-height:1.5}}
</style></head><body><div class="card"><div class="bar0"></div>
<div class="head"><div><div class="eb">DEPTH CHART USAGE</div><div class="sub">{sub_html(sub)}</div>
<h1>{escape(card['nick'])} {escape(a)}<br><span>{escape(b)}</span></h1></div>{mascot}</div>
{f'<div class="legend">{legend}</div>' if legend else ""}
<div class="chart">{_chart_svg(card)}</div>
<table><tr><th>PLAYER</th><th>SEASON</th><th>LAST 3 AVG</th><th>LAST GAME</th></tr>{body}</table>
{note}<div class="grow"></div>
<div class="foot"><div class="brand"><img src="{_u('whoopsie.webp')}" alt=""><div><div class="word">Stars of <span>Sabotage</span></div><div class="url">STARSOFSABOTAGE.COM</div></div></div><div class="legal">Data: nflverse, CC BY 4.0<br>Not affiliated with the NFL</div></div>
</div></body></html>"""


def load_depth(data_dir: Path) -> dict:
    return json.loads((data_dir / "depth.json").read_text())
