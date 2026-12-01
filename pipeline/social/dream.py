"""The Dream Wreck: the highest-scoring Sabotage lineup from last week (owner rules, Nov 15, 2026).

Posts Wednesday noon ET (two days after the week's last game). Last week's numbers only.
Slots: QB, RB, RB, WR, WR, TE, FLEX (W/R/T), SUPERFLEX (Q/W/R/T), K, DEF. FLEX is filled
before SUPERFLEX. Filling the dedicated slots first, then FLEX with the best remaining
W/R/T, then SUPERFLEX with the best remaining Q/W/R/T gives the highest possible total,
since each later slot accepts everything the earlier ones could.

Ties in a one-player slot: a defense tie goes to more points allowed (the site's Defense of
the Week rule); any other tie shows both players in the slot, "A / B" and "TM1 / TM2".
Names come straight from the data. FB counts as RB, as on the site.
"""
from __future__ import annotations

import json
from datetime import timedelta
from html import escape

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import stories  # noqa: E402

import top7  # noqa: E402
from top7 import CardError, game_done  # noqa: E402

SLOTS = [("QB", {"QB"}), ("RB", {"RB"}), ("RB", {"RB"}), ("WR", {"WR"}), ("WR", {"WR"}), ("TE", {"TE"}),
         ("FLEX", {"RB", "WR", "TE"}), ("SUPERFLEX", {"QB", "RB", "WR", "TE"}), ("K", {"K"})]
SITE = "https://starsofsabotage.com"


def slot(games: list[dict], season: int) -> list[dict]:
    from awards import week_end
    from post_times import _at
    return [{"id": f"dream-{season}-{w:02d}", "type": "dream", "week": w,
             "due": _at(week_end(games, w) + timedelta(days=2), 12)} for w in sorted({g["week"] for g in games})]


def _pos(r: dict) -> str:
    return "RB" if r["position"] == "FB" else r["position"]


def lineup(players: list[dict], defenses: list[dict]) -> list[dict]:
    """players: dicts with name, team, pos, pts. Returns slot rows with tied co-picks attached."""
    pool = sorted(players, key=lambda p: (-p["pts"], p["name"]))
    used, rows = set(), []
    for label, ok in SLOTS:
        cands = [p for p in pool if p["pos"] in ok and p["id"] not in used]
        if not cands or cands[0]["pts"] <= 0:
            raise CardError(f"no player scored for the {label} slot")
        best = cands[0]
        used.add(best["id"])
        rows.append({"slot": label, "picks": [best], "pts": best["pts"], "ok": ok})
    # Any other tie shows both: an unpicked player level with a slot's pick is listed with it.
    for r in rows:
        tied = [p for p in pool if p["pos"] in r["ok"] and p["id"] not in used and p["pts"] == r["pts"]][:2]
        used.update(p["id"] for p in tied)  # a co-pick is listed in one slot only
        r["picks"] += tied
    ds = sorted(defenses, key=lambda d: (-d["pts"], -d["points_allowed"], d["team"]))
    if not ds or ds[0]["pts"] <= 0:
        raise CardError("no defense scored")
    top = ds[0]
    ties = [d for d in ds[1:] if d["pts"] == top["pts"] and d["points_allowed"] == top["points_allowed"]]
    rows.append({"slot": "DEF", "picks": [top] + ties[:2], "pts": top["pts"], "ok": {"DEF"}})
    return rows


def build(data: dict, season: int, week: int) -> dict:
    games = [g for g in data["games"] if g["week"] == week]
    if not games or not all(game_done(g) for g in games):
        raise CardError(f"week {week}: not all final")
    cfg = top7.scoring()
    players = []
    for r in data["scores"]:
        if r["week"] != week or not int(r.get("sabotage_pts") or 0):
            continue
        item = top7.player_item(r, cfg)  # parts x rule = points, parts add to the total
        if not item["name"]:
            raise CardError(f"week {week}: a scored player has no name")
        players.append({"id": r["player_id"], "name": item["name"], "team": item["team"], "pos": _pos(r), "pts": item["pts"]})
    if not players:
        raise CardError(f"week {week}: scores missing")
    defenses = []
    for d in data["defense"]:
        if d["week"] == week:
            item = top7.defense_item(d, cfg)
            defenses.append({"name": stories.nick(d["team"]), "team": d["team"], "pts": item["pts"],
                             "points_allowed": item["points_allowed"]})
    rows = lineup(players, defenses)
    total = sum(r["pts"] for r in rows)
    return {"id": f"dream-{season}-{week:02d}", "type": "dream", "season": season, "week": week,
            "status": top7.week_status(data["meta"], season, week), "rows": rows, "total": total,
            "link": f"{SITE}/?season={season}&from={week}&to={week}"}


def _names(r: dict) -> str:
    return " / ".join(p["name"] for p in r["picks"])


def _teams(r: dict) -> str:
    return " / ".join(p["team"] for p in r["picks"])


def captions(card: dict) -> dict:
    tail = ("Provisional until stat corrections close Thursday." if card["status"] != "final" else "Final numbers.")
    best = max(card["rows"], key=lambda r: r["pts"])
    lines = "\n".join(f"{r['slot']} {_names(r)} ({_teams(r)}) {r['pts']}" for r in card["rows"])
    first = (f"Week {card['week']}'s Dream Wreck adds up to {card['total']} points of pure damage. "
             f"{_names(best)} led the way with {best['pts']}.")
    alt = "; ".join(f"{r['slot']} {_names(r)} {_teams(r)} {r['pts']}" for r in card["rows"])
    pin = {
        # Keyword first (owner, Dec 1, 2026): the search phrase, the week, then the biggest names.
        "title": top7.fit_names(f"Worst fantasy football lineup of week {card['week']} {card['season']}, ",
                                [_names(r) if r["slot"] != "DEF" else f"{_names(r)} defense"
                                 for r in sorted(card["rows"], key=lambda r: -r["pts"])]),
        "description": f"{first} The highest-scoring fantasy lineup you could have started if the worst plays won. "
                       f"Every player ranked at starsofsabotage.com.",
        "link": card["link"],
        "alt_text": f"Stars of Sabotage Dream Wreck lineup for week {card['week']}: {alt}. Total {card['total']}.",
    }
    return {
        "instagram": f"{first}\n\n{lines}\n\n{tail}\n\nWeekly rankings at starsofsabotage.com (link in bio).\n\n#fantasyfootball #fantasyfootballhumor",
        "facebook": f"{first}\n\n{lines}\n\n{tail}\n\nWeekly rankings: {card['link']}",
        "pinterest": json.dumps(pin, ensure_ascii=False, indent=1),
    }


def card_html(card: dict, trim: int = 0) -> str:
    from card_html import _u

    pad, name_px = ((9, 28), (6, 26), (4, 24))[min(trim, 2)]
    rows = "".join(
        f'<div class="s"><span class="sl{" long" if len(r["slot"]) > 4 else ""}">{escape(r["slot"])}</span>'
        f'<span class="nm">{" / ".join(f"<i>{escape(x["name"])}</i>" for x in r["picks"])}</span><span class="tm">{escape(_teams(r))}</span>'
        f'<span class="pt">{r["pts"]}</span></div>' for r in card["rows"])
    return f"""<!doctype html><html lang="en"><head><meta charset="utf-8"><title>{escape(card['id'])}</title>
<style>
@font-face{{font-family:Anton;src:url("{_u('fonts/anton-latin-400-normal.woff2')}") format("woff2")}}
@font-face{{font-family:"JetBrains Mono";font-weight:400;src:url("{_u('fonts/jetbrains-mono-latin-400-normal.woff2')}") format("woff2")}}
@font-face{{font-family:"JetBrains Mono";font-weight:700;src:url("{_u('fonts/jetbrains-mono-latin-700-normal.woff2')}") format("woff2")}}
*{{box-sizing:border-box}} body{{margin:0}}
.card{{width:1080px;height:1350px;background:#15140f;color:#ece6d8;font-family:"JetBrains Mono",monospace;display:flex;flex-direction:column;overflow:hidden}}
.bar0{{height:18px;background:#b8421f;flex:none}}
.head{{padding:44px 72px 0;display:flex;flex-direction:column;gap:8px}}
.eb{{font-size:24px;letter-spacing:6px;color:#a39b8a;font-weight:700}}
h1{{margin:0;font-family:Anton,Impact,sans-serif;font-weight:400;font-size:100px;line-height:.95;text-transform:uppercase}} h1 span{{color:#f2b705}}
.dek{{font-size:24px;color:#a39b8a}}
.list{{margin:24px 72px 0;display:flex;flex-direction:column;gap:6px}}
.s{{display:grid;grid-template-columns:170px minmax(0,1fr) 150px 110px;gap:18px;align-items:center;background:#211f18;padding:{pad}px 22px}}
.sl{{font-family:Anton,Impact,sans-serif;font-size:34px;line-height:1.1;color:#f2b705}} .sl.long{{font-size:30px}}
.nm i{{font-style:normal;white-space:nowrap}} .nm{{font-size:{name_px}px;font-weight:700;min-width:0;overflow:hidden;line-height:1.2}}
.tm{{border:2px solid #5a5446;padding:4px 0;text-align:center;font-size:20px;white-space:nowrap;overflow:hidden}}
.pt{{text-align:right;font-family:Anton,Impact,sans-serif;font-size:38px;line-height:1.1}}
.grow{{flex:1}}
.tot{{margin:0 72px 28px;display:flex;justify-content:space-between;align-items:flex-end;border-top:4px solid #f2b705;padding-top:12px}}
.tot span{{font-size:22px;letter-spacing:3px;color:#a39b8a}} .tot b{{font-family:Anton,Impact,sans-serif;font-weight:400;font-size:104px;line-height:.9;color:#f2b705}}
.foot{{flex:none;background:#0d0c09;border-top:6px solid #b8421f;padding:18px 72px;display:flex;justify-content:space-between;align-items:center;font-size:18px}}
.brand{{display:flex;align-items:center;gap:16px}} .brand img{{width:58px;height:65px}}
.word{{font-family:Anton,Impact,sans-serif;font-size:34px;line-height:1;text-transform:uppercase}} .word span{{color:#f2b705}}
.url{{font-size:16px;letter-spacing:3px;color:#a39b8a;margin-top:4px}} .legal{{text-align:right;color:#a39b8a;line-height:1.5}}
</style></head><body><div class="card"><div class="bar0"></div>
<div class="head"><div class="eb">WEEK {card['week']} · {card['season']}</div>
<h1><span>The Dream</span> Wreck</h1>
<div class="dek">The highest-scoring Sabotage lineup from last week</div></div>
<div class="list">{rows}</div>
<div class="grow"></div>
<div class="tot"><span>TOTAL DAMAGE</span><b>{card['total']}</b></div>
<div class="foot"><div class="brand"><img src="{_u('whoopsie.webp')}" alt=""><div><div class="word">Stars of <span>Sabotage</span></div><div class="url">STARSOFSABOTAGE.COM</div></div></div><div class="legal">Data: nflverse, CC BY 4.0<br>Not affiliated with the NFL</div></div>
</div></body></html>"""
