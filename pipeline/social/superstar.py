"""Super Star cards, Saturday 9 AM ET, 1080 x 1080 (owner rules, November 15, 2026).

One record per card, from the site's Super Stars page (data/records.json, written by
pipeline/records.py). The 24 records (12 stats, single game and single season) rotate one
per week. A record broken or tied during that week takes the slot instead (records.json
"alerts"). Each card carries the site's line for the record plus a computed fact: how far
the holder beat the rest of that week or season.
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
from top7 import CardError  # noqa: E402

SITE = "https://starsofsabotage.com"
PAGE = f"{SITE}/super-stars.html"
HEIGHT = 1080  # the one square card (owner, November 15, 2026)


def slots(games: list[dict], season: int) -> list[dict]:
    from awards import week_end
    from post_times import _at
    return [{"id": f"superstar-{season}-{w:02d}", "type": "superstar", "week": w,
             "due": _at(week_end(games, w) + timedelta(days=5), 9)} for w in sorted({g["week"] for g in games})]


def _records(rec: dict) -> list[tuple[dict, dict]]:
    return [(s, r) for s in rec["stats"] for r in s["records"]]


def _rows(data_dir: Path, kind: str, season: int) -> list[dict]:
    t = json.loads((data_dir / f"{kind}-{season}.json").read_text())
    return [dict(zip(t["cols"], row)) for row in t["rows"]]


def _chips(data_dir: Path, stat: dict, rec: dict, h: dict) -> tuple[list[tuple], str]:
    """Stat chips (count, label, points) for a single holder, and a computed fact."""
    cfg = top7.scoring()
    field, game = stat["stat"], rec["scope"] == "game"
    if field == "points_allowed":
        ds = [d for d in _rows(data_dir, "defense", h["season"]) if (not game or d["week"] == h["week"])]
        if game:
            others = sorted((d["points_allowed"] for d in ds if d["team"] != h["team"]), reverse=True)
            fact = f"The next-worst defense that week allowed {others[0]}." if others else ""
        else:
            tot: dict[str, int] = {}
            for d in ds:
                tot[d["team"]] = tot.get(d["team"], 0) + int(d["points_allowed"])
            rest = sorted((v for k, v in tot.items() if k != h["team"]), reverse=True)
            fact = f"The next-worst defense that season allowed {rest[0]:,}." if rest else ""
        return [], fact
    rows = [r for r in _rows(data_dir, "scores", h["season"]) if (not game or r["week"] == h["week"])]
    mine = [r for r in rows if r["player_display_name"] == h["name"]]
    if not mine:
        raise CardError(f"{h['name']} {h['season']}: not in scores-{h['season']}.json")
    if field in ("n_fg_missed", "n_pat_missed"):
        kick_cfg = cfg["kicker"]
        fg = sum(int(r.get("n_fg_missed") or 0) for r in mine)
        pat = sum(int(r.get("n_pat_missed") or 0) for r in mine)
        kick = sum(int(r.get("pts_kicking") or 0) for r in mine)
        chips = ([(fg, "missed FG" if fg == 1 else "missed FGs", kick - pat * kick_cfg["pat_missed"])] if fg else []) + \
                ([(pat, "missed PAT" if pat == 1 else "missed PATs", pat * kick_cfg["pat_missed"])] if pat else [])
        if sum(c[2] for c in chips) != kick:
            raise CardError(f"{h['name']}: kicking chips do not add to {kick}")
    else:
        chips = None
    tally: dict[str, list] = {}
    for r in mine:
        item = top7.player_item(r, cfg)
        for p in item["parts"]:
            t = tally.setdefault(p["field"], [0, 0, p["each"]])
            t[0] += p["n"]
            t[1] += p["pts"] or 0
    words = top7.WORDS
    if chips is None:
        chips = [(n, words[f][0] if n == 1 else words[f][1], pts) for f, (n, pts, each) in tally.items() if f in words and pts]
    # How far ahead of everyone else, on the record's own stat.
    key = "sabotage_pts" if field == "sabotage_pts" else field
    by: dict[str, int] = {}
    for r in rows:
        by[r["player_display_name"]] = by.get(r["player_display_name"], 0) + int(r.get(key) or 0)
    mine_v = by.pop(h["name"], 0)
    if by:
        name2, v2 = max(by.items(), key=lambda kv: kv[1])
        when = "that week" if game else "that season"
        fact = (f"{h['name'].split()[-1]} finished {mine_v - v2:,} ahead of {name2} ({v2:,}), the next best {when}."
                if mine_v > v2 else f"{name2} matched it {when} with {v2:,}.")
    else:
        fact = ""
    return chips, fact


def _solo(r: dict) -> bool:
    return r["tied"] == 1 and len(r["holders"]) == 1


def pick(rec: dict, week: int) -> tuple[dict, dict, dict | None]:
    """(stat, record, alert). A record broken outright this week wins the slot. Tied records
    are skipped, in the rotation and as alerts (owner, December 1, 2026)."""
    for a in rec.get("alerts") or []:
        if a.get("week") == week and a.get("kind") == "broken":
            for s, r in _records(rec):
                if s["stat"] == a["stat"] and r["scope"] == a["scope"] and _solo(r):
                    return s, r, a
    allr = [(s, r) for s, r in _records(rec) if _solo(r)]
    if not allr:
        raise CardError("no single-holder records")
    s, r = allr[(week - 1) % len(allr)]
    return s, r, None


WHAT = {  # the large headline above the number: "MOST <what> IN A GAME/SEASON"
    "sabotage_pts": "SABOTAGE POINTS", "n_incomplete": "INCOMPLETE PASSES", "n_sacks": "SACKS TAKEN",
    "n_ints": "INTERCEPTIONS THROWN", "n_pick_sixes": "PICK SIXES THROWN", "n_fumbles": "FUMBLES",
    "n_fumbles_lost": "FUMBLES LOST", "n_fg_missed": "MISSED FIELD GOALS", "n_pat_missed": "MISSED EXTRA POINTS",
    "points_allowed": "POINTS ALLOWED BY A DEFENSE", "n_carries": "CARRIES", "n_receptions": "CATCHES",
}


def build(data: dict, season: int, week: int) -> dict:
    data_dir = data.get("dir")
    if not data_dir or not (data_dir / "records.json").exists():
        raise CardError("records.json missing")
    rec = json.loads((data_dir / "records.json").read_text())
    s, r, alert = pick(rec, week)
    holders = r["holders"]
    h = holders[0]
    single = len(holders) == 1 and r["tied"] == 1
    chips, fact = _chips(data_dir, s, r, h) if single else ([], "")
    if not single:
        fact = ""  # the holders are listed under the number
    scope_word = "SINGLE-GAME RECORD" if r["scope"] == "game" else "SINGLE-SEASON RECORD"
    if h.get("week"):
        ctx = f"{h['team']} · {stories.nick(h['team'], h['season'])} VS {stories.nick(h['opp'], h['season'])} · WEEK {h['week']}, {h['season']}"
    else:
        ctx = f"{h['team']} · {stories.nick(h['team'], h['season'])} · {h['season']} SEASON" + (
            f" · {h['games']} GAMES" if h.get("games") else "")
    eyebrow = "SUPER STARS · SINCE 1999"
    if alert:
        eyebrow = f"SUPER STARS · {alert['title'].upper()}"
    return {"id": f"superstar-{season}-{week:02d}", "type": "superstar", "season": season, "week": week,
            "status": "final", "stat": s["stat"], "label": s["label"], "scope": r["scope"], "scope_word": scope_word,
            "what": f"MOST {WHAT[s['stat']]} IN A {'GAME' if r['scope'] == 'game' else 'SEASON'}",
            "value": r["value"], "unit": r["unit"], "name": h["name"] if single else f"{r['tied']} share it",
            "holders": holders, "single": single, "ctx": ctx if single else f"{s['label'].upper()} · {r['value']:,} {r['unit'].upper()}",
            "chips": chips, "text": alert["text"] if alert else r["text"], "fact": fact, "eyebrow": eyebrow,
            "alert": bool(alert), "link": PAGE}


def _pin_title(card: dict) -> str:
    h = card["holders"][0]
    what = WHAT[card["stat"]].lower().replace("sabotage", "Sabotage")
    where = "game" if card["scope"] == "game" else "season"
    if card["scope"] == "game" and h.get("opp"):
        ctx = f"{card['value']:,}, {stories.nick(h['team'], h['season'])} vs {stories.nick(h['opp'], h['season'])} {h['season']}"
    else:
        ctx = f"{card['value']:,} in {h['season']}"
    t = f"{card['name']}, most {what} in an NFL {where} since 1999 ({ctx})"
    return t if len(t) <= 100 else f"{card['name']}, most {what} in an NFL {where} ({ctx})"[:100]


def captions(card: dict) -> dict:
    scope = "single game" if card["scope"] == "game" else "single season"
    head = f"The {scope} record for {card['label'].lower().replace('sabotage', 'Sabotage')} stands at {card['value']:,} {card['unit']}."
    body = f"{card['text']} {card['fact']}".strip()
    who = card["name"]
    if not card["single"]:
        hs = [f"{h['name']} ({h['season']})" for h in card["holders"][:4]]
        who = ", ".join(hs[:-1]) + " and " + hs[-1]
        body += f" Shared by {who}."
    chips = ", ".join(f"{n} {l} ({p} points)" for n, l, p in card["chips"])
    pin = {
        # Keyword first (owner, Dec 1, 2026): name, what the record is, the number, team and year.
        "title": _pin_title(card),
        "description": f"{body} {head} The worst plays in NFL history since 1999, ranked by Sabotage fantasy "
                       f"football scoring, at starsofsabotage.com.",
        "link": card["link"],
        "alt_text": f"Stars of Sabotage Super Star card: {who}, {card['value']:,} {card['unit']}, "
                    f"{scope} record for {card['label'].lower()}." + (f" Breakdown: {chips}." if chips else ""),
    }
    return {
        "instagram": f"{head}\n\n{body}\n\nEvery record since 1999 at starsofsabotage.com (link in bio).\n\n#fantasyfootball #nflhistory",
        "facebook": f"{head}\n\n{body}\n\nAll the records: {card['link']}",
        "pinterest": json.dumps(pin, ensure_ascii=False, indent=1),
    }


def card_html(card: dict, trim: int = 0) -> str:
    from card_html import _u

    names = card["name"].split(" ", 1) if card["single"] else [card["name"]]
    longest = max(len(x) for x in names)
    name_px = min(64, int(420 / (0.47 * longest)))
    val = f"{card['value']:,}"
    val_px = min(260, int(470 / (0.5 * len(val))))
    chips = "" if trim >= 2 else "".join(
        f'<span class="chip"><b>{n}</b> {escape(l)} <i>= {p}</i></span>' for n, l, p in card["chips"])
    text_px = (30, 27, 25)[min(trim, 2)]
    what_px = 64 if len(card["what"]) <= 24 else 54
    fact = "" if trim >= 1 or not card["fact"] else f'<p class="fact">{escape(card["fact"])}</p>'
    holders = "" if card["single"] else "<br>".join(
        f"{escape(h['name'])} · {h['team']} · {h['season']}" + (f" WK {h['week']}" if h.get("week") else "")
        for h in card["holders"][:4])
    return f"""<!doctype html><html lang="en"><head><meta charset="utf-8"><title>{escape(card['id'])}</title>
<style>
@font-face{{font-family:Anton;src:url("{_u('fonts/anton-latin-400-normal.woff2')}") format("woff2")}}
@font-face{{font-family:"JetBrains Mono";font-weight:400;src:url("{_u('fonts/jetbrains-mono-latin-400-normal.woff2')}") format("woff2")}}
@font-face{{font-family:"JetBrains Mono";font-weight:700;src:url("{_u('fonts/jetbrains-mono-latin-700-normal.woff2')}") format("woff2")}}
*{{box-sizing:border-box}} body{{margin:0}}
.card{{width:1080px;height:1080px;background:#15140f;color:#ece6d8;font-family:"JetBrains Mono",monospace;display:flex;flex-direction:column;overflow:hidden}}
.bar0{{height:16px;background:#b8421f;flex:none}}
.head{{padding:44px 72px 0;display:flex;justify-content:space-between;align-items:flex-start;gap:24px}}
.eb{{font-size:24px;letter-spacing:6px;color:#f2b705;font-weight:700}} .sub{{font-size:22px;letter-spacing:3px;color:#a39b8a;margin-top:10px}}
.mascot{{width:120px;height:134px;flex:none}}
.what{{margin-top:14px;font-family:Anton,Impact,sans-serif;font-weight:400;font-size:{what_px}px;line-height:1;text-transform:uppercase}}
.big{{padding:0 72px;display:flex;align-items:flex-end;gap:28px;margin-top:22px}}
.val{{font-family:Anton,Impact,sans-serif;font-size:{val_px}px;line-height:.82;color:#f2b705}}
.who{{display:flex;flex-direction:column;gap:8px;padding-bottom:14px;min-width:0}}
.nm{{font-family:Anton,Impact,sans-serif;font-size:{name_px}px;line-height:.95;text-transform:uppercase;white-space:nowrap}}
.ctx{{font-size:20px;color:#a39b8a;letter-spacing:1px;line-height:1.5}}
.chips{{margin:30px 72px 0;display:flex;flex-wrap:wrap;gap:10px}}
.chip{{border:2px solid #5a5446;padding:8px 14px;font-size:20px;letter-spacing:1px;text-transform:uppercase}} .chip b{{color:#f2b705}} .chip i{{font-style:normal;color:#a39b8a}}
.text{{margin:30px 72px 0;font-size:{text_px}px;line-height:1.4}} .fact{{margin:16px 72px 0;font-size:22px;line-height:1.45;color:#a39b8a}}
.grow{{flex:1}}
.foot{{flex:none;background:#0d0c09;border-top:6px solid #b8421f;padding:16px 72px;display:flex;justify-content:space-between;align-items:center;font-size:18px}}
.brand{{display:flex;align-items:center;gap:16px}} .brand img{{width:54px;height:60px}}
.word{{font-family:Anton,Impact,sans-serif;font-size:32px;line-height:1;text-transform:uppercase}} .word span{{color:#f2b705}}
.url{{font-size:15px;letter-spacing:3px;color:#a39b8a;margin-top:4px}} .legal{{text-align:right;color:#a39b8a;line-height:1.5}}
</style></head><body><div class="card"><div class="bar0"></div>
<div class="head"><div><div class="eb">{escape(card['eyebrow'])}</div><h1 class="what">{escape(card['what'])}</h1></div>
<img class="mascot" src="{_u('whoopsie.webp')}" alt=""></div>
<div class="big"><span class="val">{val}</span><div class="who"><span class="nm">{"<br>".join(escape(x) for x in names)}</span>
<span class="ctx">{escape(card['ctx']) if card['single'] else holders}</span></div></div>
{f'<div class="chips">{chips}</div>' if chips else ''}
<p class="text">{escape(card['text'])}</p>{fact}
<div class="grow"></div>
<div class="foot"><div class="brand"><img src="{_u('whoopsie.webp')}" alt=""><div><div class="word">Stars of <span>Sabotage</span></div><div class="url">STARSOFSABOTAGE.COM/SUPER-STARS.HTML</div></div></div><div class="legal">Data: nflverse, CC BY 4.0<br>Not affiliated with the NFL</div></div>
</div></body></html>"""
