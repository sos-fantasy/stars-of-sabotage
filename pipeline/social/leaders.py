"""Season leaderboard cards (owner rules, November 15, 2026).

Two a week, one category per card, rotating through CATEGORIES:
  Tuesday noon ET    season totals through the week just finished (provisional)
  Saturday 1 PM ET   the next category, same weeks, now final (weeks go final Thursday 10 AM)
Days count from the week's last game, like the award cards.

Top 10, cut back so the list never ends on a split tie (Top 9, Top 8...). If that would
leave fewer than 5, the tie is shown instead (top7.cut_top, up to 12 rows).
Totals are summed from weekly rows that each pass top7.player_item / defense_item.
"""
from __future__ import annotations

import json
import sys
from datetime import timedelta
from html import escape
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import stories  # noqa: E402

import top7  # noqa: E402
from top7 import CardError, cut_top, game_done  # noqa: E402

SITE = "https://starsofsabotage.com"
# key, title line 2, value label, positions (None = everyone), stat field ("pts" = Sabotage points)
CATEGORIES = [
    ("saboteurs", "SABOTEURS", "SABOTAGE POINTS", None, "pts"),
    ("incompletions", "INCOMPLETIONS", "INCOMPLETE PASSES", None, "n_incomplete"),
    ("rb", "RBs", "SABOTAGE POINTS", {"RB", "FB"}, "pts"),
    ("sacks", "SACKS TAKEN", "SACKS TAKEN", None, "n_sacks"),
    ("wr", "WRs", "SABOTAGE POINTS", {"WR"}, "pts"),
    ("ints", "INTERCEPTIONS", "INTERCEPTIONS THROWN", None, "n_ints"),
    ("te", "TEs", "SABOTAGE POINTS", {"TE"}, "pts"),
    ("fumbles", "FUMBLES", "FUMBLES", None, "n_fumbles"),
    ("def", "DEFENSES", "SABOTAGE POINTS", {"DEF"}, "pts"),
    ("lost", "FUMBLES LOST", "FUMBLES LOST", None, "n_fumbles_lost"),
    ("k", "KICKERS", "KICKING POINTS", {"K"}, "pts"),
    ("catches", "CATCHES", "CATCHES", None, "n_receptions"),
    ("carries", "CARRIES", "CARRIES", None, "n_carries"),
]
WHEN = {"tue": (1, 12, 0), "sat": (5, 13, 1)}  # (days after week end, hour ET, rotation offset)


def category(week: int, which: str) -> tuple:
    return CATEGORIES[((week - 1) * 2 + WHEN[which][2]) % len(CATEGORIES)]


def slots(games: list[dict], season: int) -> list[dict]:
    from awards import week_end
    from post_times import _at
    out = []
    for w in sorted({g["week"] for g in games}):
        for which, (days, hour, _) in WHEN.items():
            out.append({"id": f"leaders-{which}-{season}-{w:02d}", "type": "leaders", "which": which, "week": w,
                        "due": _at(week_end(games, w) + timedelta(days=days), hour)})
    return out


def totals(data: dict, through: int, cat: tuple) -> list[dict]:
    _, _, _, poss, stat = cat
    cfg = top7.scoring()
    acc: dict[str, dict] = {}
    if poss == {"DEF"}:
        for d in data["defense"]:
            if d["week"] > through:
                continue
            item = top7.defense_item(d, cfg)
            a = acc.setdefault(d["team"], {"name": stories.nick(d["team"]), "team": d["team"], "pts": 0, "pos": "DEF"})
            a["pts"] += item["pts"]
        return list(acc.values())
    for r in sorted(data["scores"], key=lambda r: r["week"]):
        if r["week"] > through or (poss and r["position"] not in poss):
            continue
        item = top7.player_item(r, cfg)  # every weekly row adds up before it is counted
        a = acc.setdefault(r["player_id"], {"name": item["name"], "team": r["team"], "pts": 0, "pos": r["position"]})
        a["team"] = r["team"]  # latest team, for traded players
        a["pts"] += item["kick_pts"] if poss == {"K"} else item["pts"] if stat == "pts" else int(r.get(stat) or 0)
    return [a for a in acc.values() if a["pts"] > 0]


def build(data: dict, season: int, week: int, which: str) -> dict:
    games = [g for g in data["games"] if g["week"] == week]
    if not games or not all(game_done(g) for g in games):
        raise CardError(f"week {week}: not all final")
    cat = category(week, which)
    items = totals(data, week, cat)
    if len(items) < 5:
        raise CardError(f"{cat[0]}: scores missing")
    rows = cut_top(items, n=10, floor=5)
    key, title, label, poss, _ = cat
    pos_count: dict[str, int] = {}
    for r in rows:
        pos_count[r["pos"]] = pos_count.get(r["pos"], 0) + 1
    first, second = rows[0], rows[1]
    a, b = first["name"], second["name"]
    if poss == {"DEF"}:
        a, b = f"The {a} defense", f"the {b} defense"
    if first["pts"] > second["pts"]:
        fact = f"{a} leads {b} by {first['pts'] - second['pts']}."
    else:
        fact = f"{a} and {b} are tied at {first['pts']}."
    if poss is None and len(pos_count) >= 1:
        pos, n = max(pos_count.items(), key=lambda kv: kv[1])
        word = {"QB": "quarterbacks", "RB": "running backs", "WR": "wide receivers", "TE": "tight ends",
                "FB": "fullbacks", "K": "kickers"}.get(pos, pos)
        fact += f" Every one of the top {len(rows)} is a {word[:-1]}." if n == len(rows) else \
            f" {n} of the top {len(rows)} are {word}."
    status = top7.week_status(data["meta"], season, week)
    return {"id": f"leaders-{which}-{season}-{week:02d}", "type": "leaders", "which": which, "season": season,
            "week": week, "status": status, "cat": key, "title": title, "label": label, "rows": rows,
            "n": len(rows), "fact": fact, "defense": poss == {"DEF"},
            "link": f"{SITE}/?season={season}&from=1&to={week}"}


PHRASE = {  # "Top 10 ..." in captions
    "saboteurs": "saboteurs", "incompletions": "in incompletions", "rb": "RB saboteurs",
    "sacks": "in sacks taken", "wr": "WR saboteurs", "ints": "in interceptions thrown", "te": "TE saboteurs",
    "fumbles": "in fumbles", "def": "defenses by Sabotage points", "lost": "in fumbles lost",
    "k": "kickers by kicking points", "catches": "in catches", "carries": "in carries",
}


PIN_KW = {  # what someone would type into Pinterest search
    # Accurate on its own: RB/WR/TE Sabotage points include catches and carries, so those are rankings,
    # not "worst" lists. Kicker points are missed kicks; defense points are points allowed.
    "saboteurs": "Worst plays in the NFL", "incompletions": "Most incompletions in the NFL",
    "rb": "Sabotage fantasy rankings, running backs", "sacks": "Most sacks taken in the NFL",
    "wr": "Sabotage fantasy rankings, wide receivers", "ints": "Most interceptions thrown in the NFL",
    "te": "Sabotage fantasy rankings, tight ends", "fumbles": "Most fumbles in the NFL",
    "def": "Worst NFL defenses", "lost": "Most fumbles lost in the NFL", "k": "Most missed kicks in the NFL",
    "catches": "Most catches in the NFL", "carries": "Most carries in the NFL",
}


def captions(card: dict) -> dict:
    tail = ("Provisional until stat corrections close Thursday." if card["status"] != "final" else "Final numbers.")
    phrase = PHRASE[card["cat"]]
    head = f"Top {card['n']} {phrase} through week {card['week']} of the {card['season']} season."
    lines = "\n".join(f"{r['rank']}. {r['name']} ({r['team']}) {r['pts']}" for r in card["rows"])
    alt = "; ".join(f"{r['rank']}. {r['name']} {r['team']} {r['pts']}" for r in card["rows"])
    pin = {
        # Keyword first (owner, Dec 1, 2026): the search phrase, the season, then the leaders' names.
        "title": top7.fit_names(f"{PIN_KW[card['cat']]} {card['season']}, ", [r["name"] for r in card["rows"]],
                                f" lead through week {card['week']}"),
        "description": f"{head} {card['fact']} " + ", ".join(f"{r['name']} ({r['team']}) {r['pts']}" for r in card["rows"][:5]) +
                       f". Fantasy football where the worst plays score, every NFL player ranked at starsofsabotage.com.",
        "link": card["link"],
        "alt_text": f"Stars of Sabotage leaderboard, top {card['n']} {phrase}, weeks 1 to {card['week']} of {card['season']}: {alt}.",
    }
    return {
        "instagram": f"{head}\n\n{lines}\n\n{card['fact']} {tail}\n\nFull rankings at starsofsabotage.com (link in bio).\n\n#fantasyfootball #fantasyfootballhumor",
        "facebook": f"{head}\n\n{lines}\n\n{card['fact']} {tail}\n\nFull rankings: {card['link']}",
        "pinterest": json.dumps(pin, ensure_ascii=False, indent=1),
    }


def card_html(card: dict, trim: int = 0) -> str:
    from card_html import _u

    n = len(card["rows"])
    gap, name_px, num_px = ((14, 28, 48), (8, 26, 42), (4, 24, 38))[min(trim + (1 if n > 10 else 0), 2)]
    best = max(r["pts"] for r in card["rows"]) or 1
    rows = "".join(
        f'<div class="r"><span class="rk">{escape(r["rank"])}</span><div class="mid">'
        f'<div class="nm"><b>{escape(r["name"])}</b><span>{escape(r["team"])}</span></div>'
        f'<div class="bar"><i style="width:{r["pts"] / best * 100:.1f}%;background:{"#f2b705" if r["pts"] == best else "#ece6d8"}"></i></div></div>'
        f'<span class="pt">{r["pts"]}</span></div>' for i, r in enumerate(card["rows"]))
    title_px = 150 if len(card["title"]) <= 9 else 112 if len(card["title"]) <= 13 else 96
    sub = f"{card['season']} · WEEKS 1 TO {card['week']}"
    fact = "" if trim >= 2 else f'<div class="fact">{escape(card["fact"])}</div>'
    return f"""<!doctype html><html lang="en"><head><meta charset="utf-8"><title>{escape(card['id'])}</title>
<style>
@font-face{{font-family:Anton;src:url("{_u('fonts/anton-latin-400-normal.woff2')}") format("woff2")}}
@font-face{{font-family:"JetBrains Mono";font-weight:400;src:url("{_u('fonts/jetbrains-mono-latin-400-normal.woff2')}") format("woff2")}}
@font-face{{font-family:"JetBrains Mono";font-weight:700;src:url("{_u('fonts/jetbrains-mono-latin-700-normal.woff2')}") format("woff2")}}
*{{box-sizing:border-box}} body{{margin:0}}
.card{{width:1080px;height:1350px;background:#15140f;color:#ece6d8;font-family:"JetBrains Mono",monospace;display:flex;flex-direction:column;overflow:hidden}}
.bar0{{height:18px;background:#b8421f;flex:none}}
.head{{padding:52px 72px 0;display:flex;justify-content:space-between;align-items:flex-end;gap:24px}}
h1{{margin:0;font-family:Anton,Impact,sans-serif;font-weight:400;font-size:{title_px}px;line-height:.9;text-transform:uppercase}} h1 span{{color:#f2b705}}
.meta{{text-align:right;display:flex;flex-direction:column;gap:8px;font-size:24px;flex:none}} .meta span:first-child{{color:#a39b8a;letter-spacing:4px}} .meta span:last-child{{font-weight:700}}
.list{{margin:40px 72px 0;display:flex;flex-direction:column;gap:{gap}px}}
.r{{display:grid;grid-template-columns:76px minmax(0,1fr) 120px;gap:18px;align-items:center}}
.rk{{font-family:Anton,Impact,sans-serif;font-size:{num_px - 4}px;color:#f2b705;text-align:right;white-space:nowrap}}
.mid{{display:flex;flex-direction:column;gap:6px;min-width:0}}
.nm{{display:flex;gap:14px;align-items:baseline;font-size:{name_px}px;min-width:0;overflow:hidden;white-space:nowrap}} .nm span{{font-size:20px;color:#a39b8a}}
.bar{{height:14px;background:#2a2820}} .bar i{{display:block;height:14px}}
.pt{{font-family:Anton,Impact,sans-serif;font-size:{num_px}px;text-align:right}}
.grow{{flex:1}} .fact{{margin:0 72px 28px;font-size:22px;color:#a39b8a;line-height:1.4}}
.foot{{flex:none;background:#0d0c09;border-top:6px solid #b8421f;padding:18px 72px;display:flex;justify-content:space-between;align-items:center;font-size:18px}}
.brand{{display:flex;align-items:center;gap:16px}} .brand img{{width:58px;height:65px}}
.word{{font-family:Anton,Impact,sans-serif;font-size:34px;line-height:1;text-transform:uppercase}} .word span{{color:#f2b705}}
.url{{font-size:16px;letter-spacing:3px;color:#a39b8a;margin-top:4px}} .legal{{text-align:right;color:#a39b8a;line-height:1.5}}
</style></head><body><div class="card"><div class="bar0"></div>
<div class="head"><h1>Top {card['n']}<br><span>{escape(card['title'])}</span></h1>
<div class="meta"><span>{escape(card['label'])}</span><span>{escape(sub)}</span></div></div>
<div class="list">{rows}</div>
<div class="grow"></div>{fact}
<div class="foot"><div class="brand"><img src="{_u('whoopsie.webp')}" alt=""><div><div class="word">Stars of <span>Sabotage</span></div><div class="url">STARSOFSABOTAGE.COM</div></div></div><div class="legal">Data: nflverse, CC BY 4.0<br>Not affiliated with the NFL</div></div>
</div></body></html>"""
