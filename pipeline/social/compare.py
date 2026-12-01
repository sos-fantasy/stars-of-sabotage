"""Comparison cards, Sunday 9 AM ET (owner rules, November 15, 2026).

Two random players from one position's top 10 (season Sabotage points through the last
week, final by Thursday), side by side. Stats first, Sabotage points included. The
position rotates QB, RB, WR, TE by week. The pair is chosen by a seeded shuffle of all 45
pairs, so a re-run picks the same pair, and any pair already used this season (read from
earlier comparison cards in social/outbox) is skipped.
"""
from __future__ import annotations

import hashlib
import json
import random
import sys
from datetime import timedelta
from html import escape
from itertools import combinations
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import stories  # noqa: E402

import top7  # noqa: E402
from top7 import CardError, game_done  # noqa: E402

SITE = "https://starsofsabotage.com"
OUTBOX = Path(__file__).resolve().parents[2] / "social" / "outbox"
ROTATION = ["QB", "RB", "WR", "TE"]
POS_WORD = {"QB": "QBs", "RB": "RBs", "WR": "WRs", "TE": "TEs"}
STATS = [  # field, label; a row shows when either player has any
    ("n_incomplete", "Incompletions"), ("n_sacks", "Sacks taken"), ("n_ints", "Interceptions"),
    ("n_pick_sixes", "Pick sixes"), ("n_fumbles", "Fumbles"), ("n_fumbles_lost", "Fumbles lost"),
    ("n_carries", "Carries"), ("n_targets", "Targets"), ("n_receptions", "Catches"),
]
COLORS = ("#3987e5", "#d95926")  # site chart slots 1 and 2, as on the Battlefield page


def slots(games: list[dict], season: int) -> list[dict]:
    from awards import week_end
    from post_times import _at
    # Sunday morning after the week went final: six days after a Monday finish.
    return [{"id": f"compare-{season}-{w:02d}", "type": "compare", "week": w,
             "due": _at(week_end(games, w) + timedelta(days=6), 9)} for w in sorted({g["week"] for g in games})]


def season_lines(data: dict, through: int, pos: str) -> list[dict]:
    cfg = top7.scoring()
    acc: dict[str, dict] = {}
    for r in sorted(data["scores"], key=lambda r: r["week"]):
        p = "RB" if r["position"] == "FB" else r["position"]
        if r["week"] > through or p != pos:
            continue
        item = top7.player_item(r, cfg)
        a = acc.setdefault(r["player_id"], {"id": r["player_id"], "name": item["name"], "team": r["team"],
                                            "pos": pos, "pts": 0, "games": 0, **{f: 0 for f, _ in STATS}})
        a["team"] = r["team"]
        a["pts"] += item["pts"]
        a["games"] += 1
        for f, _ in STATS:
            a[f] += int(r.get(f) or 0)
    ranked = sorted(acc.values(), key=lambda a: (-a["pts"], a["name"]))
    for i, a in enumerate(ranked):
        a["rank"] = i + 1
    return ranked


def used_pairs(season: int, skip_id: str) -> set[frozenset]:
    out = set()
    if OUTBOX.exists():
        for d in OUTBOX.glob(f"compare-{season}-*"):
            if d.name == skip_id:
                continue
            try:
                m = json.loads((d / "meta.json").read_text())
                out.add(frozenset(m["pair"]))
            except (OSError, KeyError, ValueError):
                continue
    return out


def choose(top10: list[dict], seed: str, used: set[frozenset]) -> tuple[dict, dict]:
    pairs = list(combinations(top10, 2))
    random.Random(int(hashlib.sha256(seed.encode()).hexdigest(), 16)).shuffle(pairs)
    for a, b in pairs:
        if frozenset((a["id"], b["id"])) not in used:
            return (a, b) if a["rank"] < b["rank"] else (b, a)
    raise CardError(f"{seed}: every pair already used this season")


def build(data: dict, season: int, week: int) -> dict:
    games = [g for g in data["games"] if g["week"] == week]
    if not games or not all(game_done(g) for g in games):
        raise CardError(f"week {week}: not all final")
    pos = ROTATION[(week - 1) % len(ROTATION)]
    ranked = season_lines(data, week, pos)
    if len(ranked) < 10:
        raise CardError(f"{pos}: scores missing")
    cid = f"compare-{season}-{week:02d}"
    a, b = choose(ranked[:10], f"{season}-{week}-{pos}", used_pairs(season, cid))
    rows = [(label, a[f], b[f]) for f, label in STATS if a[f] or b[f]]
    return {"id": cid, "type": "compare", "season": season, "week": week, "pos": pos,
            "status": top7.week_status(data["meta"], season, week), "a": a, "b": b, "rows": rows,
            "pair": [a["id"], b["id"]],
            "link": f"{SITE}/compare.html?ids={a['id']},{b['id']}&season={season}"}


def _pg(p: dict) -> str:
    return f"{p['pts'] / p['games']:.1f}" if p["games"] else "0"


def captions(card: dict) -> dict:
    a, b, w = card["a"], card["b"], card["week"]
    lead, trail = (a, b) if a["pts"] >= b["pts"] else (b, a)
    gap = lead["pts"] - trail["pts"]
    big = max(card["rows"], key=lambda r: abs(r[1] - r[2]))
    more = a["name"] if big[1] > big[2] else b["name"]
    first = (f"{a['name']} ({a['team']}) vs {b['name']} ({b['team']}), two of the top 10 {POS_WORD[card['pos']]} "
             f"in Sabotage points through week {w}.")
    second = (f"{lead['name']} leads by {gap} ({lead['pts']} to {trail['pts']}). " if gap else
              f"Dead even at {lead['pts']} each. ") + \
             f"The biggest gap: {more} has {abs(big[1] - big[2])} more {big[0].lower()}."
    lines = "\n".join(f"{lab}: {x} to {y}" for lab, x, y in card["rows"])
    pin = {
        "title": f"{a['name']} vs {b['name']}, fantasy football stats through week {w} of {card['season']}",
        "description": f"{first} {second} Compare any players at starsofsabotage.com.",
        "link": card["link"],
        "alt_text": f"Stars of Sabotage comparison card, {a['name']} vs {b['name']}: " +
                    "; ".join(f"{lab} {x} to {y}" for lab, x, y in card["rows"]) +
                    f"; Sabotage points {a['pts']} to {b['pts']}.",
    }
    return {
        "instagram": f"{first}\n\n{second}\n\n{lines}\nSabotage points: {a['pts']} to {b['pts']}\n\nCompare any two players at starsofsabotage.com (link in bio).\n\n#fantasyfootball #fantasyfootballhumor",
        "facebook": f"{first}\n\n{second}\n\n{lines}\nSabotage points: {a['pts']} to {b['pts']}\n\nCompare them yourself: {card['link']}",
        "pinterest": json.dumps(pin, ensure_ascii=False, indent=1),
    }


def card_html(card: dict, trim: int = 0) -> str:
    from card_html import _u

    a, b = card["a"], card["b"]
    pad = (12, 8, 5)[min(trim, 2)]
    name_px = min(84, int(400 / (0.47 * max(len(w) for p in (a, b) for w in p["name"].split()))))

    def cell(x, y):
        return f'<span class="v{" hi" if x > y else ""}">{x}</span>'
    body = "".join(f'<div class="tr">{cell(x, y)}<span class="lab">{escape(lab)}</span>{cell(y, x)}</div>'
                   for lab, x, y in card["rows"])

    def side(p, color, align):
        nm = "<br>".join(escape(x) for x in p["name"].split(" ", 1))
        return (f'<div class="side {align}"><div class="nm" style="color:{color}">{nm}</div>'
                f'<div class="chip"><b>{escape(p["team"])}</b><span>No. {p["rank"]} {p["pos"]} · {p["games"]} games</span></div></div>')
    pa, pb = a["pts"], b["pts"]
    return f"""<!doctype html><html lang="en"><head><meta charset="utf-8"><title>{escape(card['id'])}</title>
<style>
@font-face{{font-family:Anton;src:url("{_u('fonts/anton-latin-400-normal.woff2')}") format("woff2")}}
@font-face{{font-family:"JetBrains Mono";font-weight:400;src:url("{_u('fonts/jetbrains-mono-latin-400-normal.woff2')}") format("woff2")}}
@font-face{{font-family:"JetBrains Mono";font-weight:700;src:url("{_u('fonts/jetbrains-mono-latin-700-normal.woff2')}") format("woff2")}}
*{{box-sizing:border-box}} body{{margin:0}}
.card{{width:1080px;height:1350px;background:#15140f;color:#ece6d8;font-family:"JetBrains Mono",monospace;display:flex;flex-direction:column;overflow:hidden}}
.bar0{{height:18px;background:#b8421f;flex:none}}
.head{{padding:46px 72px 0}} .eb{{font-size:24px;letter-spacing:6px;color:#f2b705;font-weight:700}} .sub{{font-size:22px;letter-spacing:3px;color:#a39b8a;margin-top:10px}}
.vs{{margin:30px 72px 0;display:grid;grid-template-columns:1fr 90px 1fr;align-items:center}}
.side{{min-width:0}} .side.r{{text-align:right}} .vsw{{font-family:Anton,Impact,sans-serif;font-size:56px;color:#5a5446;text-align:center}}
.nm{{font-family:Anton,Impact,sans-serif;font-size:{name_px}px;line-height:.95;text-transform:uppercase;white-space:nowrap}}
.chip{{margin-top:14px;display:flex;gap:12px;align-items:center;font-size:20px;color:#a39b8a}} .side.r .chip{{justify-content:flex-end}}
.chip b{{border:2px solid #ece6d8;color:#ece6d8;padding:4px 10px}}
.tbl{{margin:34px 72px 0}} .tr{{display:grid;grid-template-columns:1fr 360px 1fr;align-items:center;padding:{pad}px 0;border-bottom:2px solid #3a372d}}
.lab{{text-align:center;font-size:20px;letter-spacing:2px;color:#a39b8a;text-transform:uppercase}}
.v{{font-family:Anton,Impact,sans-serif;font-size:44px;color:#ece6d8}} .tr .v:last-child{{text-align:right}} .v.hi{{color:#f2b705}}
.grow{{flex:1}}
.tot{{margin:0 72px 30px;display:grid;grid-template-columns:1fr auto 1fr;align-items:end;border-top:4px solid #f2b705;padding-top:16px}}
.tot .big{{font-family:Anton,Impact,sans-serif;font-size:120px;line-height:.9}} .tot .big.r{{text-align:right}}
.tot .mid{{text-align:center;font-size:20px;letter-spacing:3px;color:#a39b8a;line-height:1.6;padding-bottom:8px}}
.pg{{font-size:20px;color:#a39b8a;margin-top:6px}} .r .pg{{text-align:right}}
.foot{{flex:none;background:#0d0c09;border-top:6px solid #b8421f;padding:18px 72px;display:flex;justify-content:space-between;align-items:center;font-size:18px}}
.brand{{display:flex;align-items:center;gap:16px}} .brand img{{width:58px;height:65px}}
.word{{font-family:Anton,Impact,sans-serif;font-size:34px;line-height:1;text-transform:uppercase}} .word span{{color:#f2b705}}
.url{{font-size:16px;letter-spacing:3px;color:#a39b8a;margin-top:4px}} .legal{{text-align:right;color:#a39b8a;line-height:1.5}}
</style></head><body><div class="card"><div class="bar0"></div>
<div class="head"><div class="eb">HEAD TO HEAD · {POS_WORD[card['pos']].upper()}</div><div class="sub">{card['season']} · WEEKS 1 TO {card['week']} · SEASON TOTALS</div></div>
<div class="vs">{side(a, COLORS[0], "l")}<div class="vsw">VS</div>{side(b, COLORS[1], "r")}</div>
<div class="tbl">{body}</div>
<div class="grow"></div>
<div class="tot"><div><div class="big" style="color:{"#f2b705" if pa > pb else "#ece6d8"}">{pa}</div><div class="pg">{_pg(a)} per game</div></div>
<div class="mid">SABOTAGE<br>POINTS</div>
<div class="r"><div class="big r" style="color:{"#f2b705" if pb > pa else "#ece6d8"}">{pb}</div><div class="pg">{_pg(b)} per game</div></div></div>
<div class="foot"><div class="brand"><img src="{_u('whoopsie.webp')}" alt=""><div><div class="word">Stars of <span>Sabotage</span></div><div class="url">STARSOFSABOTAGE.COM</div></div></div><div class="legal">Data: nflverse, CC BY 4.0<br>Not affiliated with the NFL</div></div>
</div></body></html>"""
