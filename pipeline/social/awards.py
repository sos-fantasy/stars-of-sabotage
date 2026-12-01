"""Weekly award cards (owner schedule, November 15, 2026), all for the week just finished:

  Tuesday 1 PM ET    Saboteur of the Week   (most Sabotage points, any position)
  Wednesday 9 AM     Best Non-QB Saboteur
  Wednesday 1 PM     Butterfingers          (most fumble points, 2+ fumbles; no card if nobody)
  Thursday 9 AM      Kicker of the Week     (no card if no kicker scored)
  Thursday 1 PM      Defense of the Week    (tiebreak: most points allowed)

Days count from the week's last game (normally Monday night), so a week ending on a
Sunday or Saturday shifts with it. Winners and lines come from pipeline/stories.py, the
same code that writes the site's Wreckage Report, so the card and the site always agree.
Every number on the card is rebuilt from the scored data and checked by top7.player_item
or top7.defense_item (parts x rule = points, parts add to the total).

Best Non-QB: when the Saboteur of the Week is a quarterback this is the site's pick. When
he is not, the card goes to the next best non-QB, non-kicker, so the card never repeats
Tuesday's player.
"""
from __future__ import annotations

import json
import sys
from datetime import date, timedelta
from html import escape
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import stories  # noqa: E402

import top7  # noqa: E402
from top7 import CardError, game_done  # noqa: E402

ART = (Path(__file__).resolve().parent / "art" / "family-fade.webp").as_uri()
SITE = "https://starsofsabotage.com"

# kind: (days after the week's last game, hour ET, eyebrow, stories kind)
AWARDS = {
    "saboteur": (1, 13, "SABOTEUR OF THE WEEK", "top"),
    "nonqb": (2, 9, "BEST NON-QB SABOTEUR", "top_nonqb"),
    "butterfingers": (2, 13, "BUTTERFINGERS AWARD", "fumbles"),
    "kicker": (3, 9, "KICKER OF THE WEEK", "kicker"),
    "defense": (3, 13, "DEFENSE OF THE WEEK", "defense"),
}
LABELS = {  # table labels: (one, many)
    "n_incomplete": ("Incompletion", "Incompletions"), "n_ints": ("Interception", "Interceptions"),
    "n_pick_sixes": ("Pick six", "Pick sixes"), "n_sacks": ("Sack taken", "Sacks taken"),
    "n_fumbles": ("Fumble", "Fumbles"), "n_fumbles_lost": ("Fumble lost", "Fumbles lost"),
    "n_carries": ("Carry", "Carries"), "n_receptions": ("Catch", "Catches"),
}


def week_end(games: list[dict], week: int) -> date:
    return max(date.fromisoformat(g["gameday"]) for g in games if g["week"] == week)


def slots(games: list[dict], season: int) -> list[dict]:
    from post_times import _at
    out = []
    for week in sorted({g["week"] for g in games}):
        end = week_end(games, week)
        for kind, (days, hour, _, _) in AWARDS.items():
            out.append({"id": f"award-{kind}-{season}-{week:02d}", "type": "award", "award": kind,
                        "week": week, "due": _at(end + timedelta(days=days), hour)})
    return out


def _rows(data: dict, week: int) -> tuple[list[dict], list[dict]]:
    cfg = top7.scoring()["offense"]
    p6 = cfg["interception_thrown"] + cfg["pick_six_thrown"]
    players = []
    for r in data["scores"]:
        if r["week"] != week:
            continue
        r = dict(r)
        for k in ("n_fumbles", "n_fumbles_lost", "n_pick_sixes", "pts_kicking", "n_pat_missed", "n_receptions"):
            r[k] = int(r.get(k) or 0)
        r["pts_fumbles"] = int(r.get("pts_fumble") or 0) + int(r.get("pts_fumble_lost") or 0)
        r["p6_value"] = p6
        players.append(r)
    defenses = [d for d in data["defense"] if d["week"] == week]
    return players, defenses


def _site_text(data: dict, week: int, kind: str, who: str) -> str | None:
    """The line the site published for this award, when the site's report is on this week.
    It carries details the score files do not, such as missed-kick distances."""
    h = (data.get("meta") or {}).get("highlights") or {}
    if h.get("week") != week:
        return None
    for s in h.get("stories", []):
        if s["kind"].startswith(kind) and s["who"] == who:
            return s["text"]
    return None


def pick(data: dict, season: int, week: int, award: str) -> dict:
    games = [g for g in data["games"] if g["week"] == week]
    if not games or not all(game_done(g) for g in games):
        raise CardError(f"week {week}: not all final")
    players, defenses = _rows(data, week)
    if not players:
        raise CardError(f"week {week}: scores missing")
    built = stories.build(week, players, defenses, season)
    by_kind = {s["kind"]: s for s in built}
    ranked = sorted(players, key=lambda r: (-r["sabotage_pts"], r["player_display_name"]))
    _, _, eyebrow, skind = AWARDS[award]
    if award == "saboteur":
        s = by_kind.get("top") or by_kind.get("top_nonqb")
        row = ranked[0]
    elif award == "nonqb":
        if ranked[0]["position"] == "QB":
            s = by_kind.get("top_nonqb")
            row = next((r for r in players if s and r["player_display_name"] == s["who"]), None)
        else:  # Tuesday's winner is already a non-QB: next one, never the same player
            fum = by_kind.get("fumbles")
            pool = [r for r in ranked[1:] if r["position"] not in ("QB", "K")
                    and not (fum and r["player_display_name"] == fum["who"])]
            row = pool[0] if pool and pool[0]["sabotage_pts"] > 0 else None
            s = None
            if row:
                s = {"kind": "top_nonqb", "who": row["player_display_name"], "text": stories._pick("top_nonqb", week).format(
                    name=row["player_display_name"], line=stories.stat_line(row), pts=row["sabotage_pts"])}
    else:
        s = by_kind.get(skind)
        row = None
        if s and award != "defense":
            row = next(r for r in players if r["player_display_name"] == s["who"])
    if not s:
        return {}  # nobody earned it this week: no card, and not an error
    text = _site_text(data, week, s["kind"], s["who"])
    if not text and s["kind"] == "kicker":
        # The score files have no miss distances, so stories.kick_line would read "A tidy day".
        # Say what the counts show instead.
        fg, pat = int(row.get("n_fg_missed") or 0), int(row.get("n_pat_missed") or 0)
        bits = ([stories._plural(fg, "missed field goal")] if fg else []) + (
            [stories._plural(pat, "missed extra point")] if pat else [])
        kline = " and ".join(bits)
        text = stories._pick("kicker", week).format(name=s["who"], kline=kline[0].upper() + kline[1:], pts=row["pts_kicking"])
    text = text or s["text"]
    cfg = top7.scoring()
    if award == "defense":
        d = next(x for x in defenses if f"{stories.nick(x['team'])} defense" == s["who"])
        item = top7.defense_item(d, cfg)
        opp, team = d["opponent"], d["team"]
    else:
        item = top7.player_item(row, cfg)
        opp, team = row["opponent_team"], row["team"]
    return {"story": s, "text": text, "item": item, "row": row, "opp": opp, "team": team, "eyebrow": eyebrow}


def table(award: str, item: dict, row: dict | None) -> tuple[list[str], list[tuple], int]:
    """(column heads, rows of (label, count, each, points), big number)."""
    kick_cfg = top7.scoring()["kicker"]
    if award == "defense":
        b = item.get("bucket") or ""
        return (["STAT", "COUNT", "BRACKET", "= POINTS"],
                [("Points allowed", item["points_allowed"], b, item["pts"])], item["pts"])
    if award == "kicker":
        pat, fg = int(row.get("n_pat_missed") or 0), int(row.get("n_fg_missed") or 0)
        pat_pts = pat * kick_cfg["pat_missed"]
        fg_pts = item["kick_pts"] - pat_pts
        rows = []
        if fg:
            rows.append(("Missed field goal" if fg == 1 else "Missed field goals", fg,
                         f"x {fg_pts}" if fg == 1 else "by yards", fg_pts))
        if pat:
            rows.append(("Missed extra point" if pat == 1 else "Missed extra points", pat, f"x {kick_cfg['pat_missed']}", pat_pts))
        if sum(r[3] for r in rows) != item["kick_pts"] or fg_pts < 0:
            raise CardError(f"{item['name']}: kicking rows do not add to {item['kick_pts']}")
        return (["STAT", "COUNT", "x PTS EACH", "= POINTS"], rows, item["kick_pts"])
    parts = item["parts"]
    if award == "butterfingers":
        parts = [p for p in parts if p["field"] in ("n_fumbles", "n_fumbles_lost")]
    rows = [(LABELS[p["field"]][0 if p["n"] == 1 else 1], p["n"], f"x {p['each']}", p["pts"])
            for p in parts if p["each"] is not None]
    total = sum(r[3] for r in rows)
    if award != "butterfingers" and total != item["pts"]:
        raise CardError(f"{item['name']}: table adds to {total}, card says {item['pts']}")
    return (["STAT", "COUNT", "x PTS EACH", "= POINTS"], rows, total)


def build(data: dict, season: int, week: int, award: str) -> dict:
    p = pick(data, season, week, award)
    if not p:
        raise CardError(f"no {award} award in week {week}: nobody qualified")
    heads, rows, big = table(award, p["item"], p["row"])
    joke = p["text"]
    if award in ("saboteur", "nonqb"):  # the table carries the numbers: keep the joke, drop the stat tail
        line = stories.stat_line(p["row"])
        joke = joke.split(f" {line}.")[0] if f" {line}." in joke else joke
    item = p["item"]
    name = item["name"]
    big_label = {"butterfingers": "FUMBLE POINTS", "kicker": "KICKING POINTS"}.get(award, "SABOTAGE POINTS")
    return {
        "id": f"award-{award}-{season}-{week:02d}", "type": "award", "award": award, "season": season, "week": week,
        "status": top7.week_status(data["meta"], season, week), "eyebrow": p["eyebrow"], "name": name,
        "team": p["team"], "opp": p["opp"], "pos": item["pos"], "nick": stories.nick(p["team"]),
        "joke": joke, "text": p["text"], "heads": heads, "rows": rows, "big": big, "big_label": big_label,
        "total": item["pts"], "link": f"{SITE}/?season={season}&from={week}&to={week}",
    }


def captions(card: dict) -> dict:
    title = card["eyebrow"].title().replace("Non-Qb", "Non-QB").replace(" Of The ", " of the ")
    tail = ("Provisional until stat corrections close Thursday." if card["status"] != "final" else "Final numbers.")
    extra = (f" {card['total']} Sabotage points in all." if card["award"] == "butterfingers" and card["total"] != card["big"] else "")
    the = "the " if card["award"] == "butterfingers" else ""
    head = f"{card['name']} ({card['team']}) wins {the}{title} for week {card['week']}."
    body = f"{card['text']}{extra}"
    rows = "; ".join(f"{r[0]} {r[1]}, {r[3]} points" for r in card["rows"])
    pin = {
        "title": f"{card['name']}, {title} for week {card['week']} of {card['season']}",
        "description": f"{card['text']}{extra} Every player ranked by the plays that hurt his team at starsofsabotage.com.",
        "link": card["link"],
        "alt_text": f"Stars of Sabotage {title} card for week {card['week']}: {card['name']}, {card['team']}. {rows}. Total {card['big']} {card['big_label'].lower()}.",
    }
    return {
        "instagram": f"{head}\n\n{body}\n\n{tail}\n\nWeekly rankings at starsofsabotage.com (link in bio).\n\n#fantasyfootball #fantasyfootballhumor",
        "facebook": f"{head}\n\n{body}\n\n{tail}\n\nWeekly rankings: {card['link']}",
        "pinterest": json.dumps(pin, ensure_ascii=False, indent=1),
    }


def _name_lines(name: str) -> list[str]:
    w = name.split()
    if len(w) == 1:
        return w
    if name.endswith(" defense"):
        return [name[: -len(" defense")], "Defense"]
    return [w[0], " ".join(w[1:])]


def card_html(card: dict, trim: int = 0) -> str:
    from card_html import _u, sub_html

    lines = _name_lines(card["name"])
    longest = max(len(x) for x in lines)
    width = 556 if trim < 2 else 936  # beside the art, or full width once the art is dropped
    size = min(146, int(width / (0.47 * longest)))
    if trim >= 1:
        size = min(size, 118)
    sub = f"WEEK {card['week']} · {card['season']} · VS {card['opp']}"
    art = "" if trim >= 2 else f'<img class="art" src="{ART}" alt="">'
    head = "".join(f'<span class="{"r" if k else "l"}">{escape(h)}</span>' for k, h in enumerate(card["heads"]))
    body = "".join(
        f'<div class="tr"><span>{escape(str(a))}</span><span class="r">{b}</span><span class="r dim">{escape(str(c))}</span>'
        f'<span class="r b">{d}</span></div>' for a, b, c, d in card["rows"])
    note = (f'<p class="note">{card["total"]} Sabotage points in all this week.</p>'
            if card["award"] == "butterfingers" and card["total"] != card["big"] else "")
    return f"""<!doctype html><html lang="en"><head><meta charset="utf-8"><title>{escape(card['id'])}</title>
<style>
@font-face{{font-family:Anton;src:url("{_u('fonts/anton-latin-400-normal.woff2')}") format("woff2")}}
@font-face{{font-family:"JetBrains Mono";font-weight:400;src:url("{_u('fonts/jetbrains-mono-latin-400-normal.woff2')}") format("woff2")}}
@font-face{{font-family:"JetBrains Mono";font-weight:700;src:url("{_u('fonts/jetbrains-mono-latin-700-normal.woff2')}") format("woff2")}}
*{{box-sizing:border-box}} body{{margin:0}}
.card{{width:1080px;height:1350px;background:#15140f;color:#ece6d8;font-family:"JetBrains Mono",monospace;display:flex;flex-direction:column;overflow:hidden}}
.bar0{{height:18px;background:#b8421f;flex:none}}
.head{{padding:52px 72px 0;display:flex;justify-content:space-between;align-items:flex-start;gap:24px}}
.mid{{display:flex;flex-direction:column;gap:10px;padding-top:8px;min-width:0}}
.eb{{font-size:26px;letter-spacing:6px;color:#f2b705;font-weight:700}} .sub{{font-size:22px;letter-spacing:3px;color:#a39b8a}}
h1.nm{{margin:26px 0 0;font-family:Anton,Impact,sans-serif;font-weight:400;font-size:{size}px;line-height:.92;color:#f2b705;text-transform:uppercase;white-space:nowrap;overflow:hidden}}
.chip{{display:flex;gap:14px;align-items:center;margin-top:12px}} .chip b{{border:2px solid #ece6d8;padding:6px 14px;font-size:24px}} .chip span{{font-size:24px;color:#a39b8a}}
.art{{width:380px;height:380px;flex:none;margin:-20px -40px 0 0}}
.joke{{margin:32px 72px 0;font-size:29px;line-height:1.45}}
.tbl{{margin:32px 72px 0}} .th,.tr{{display:grid;grid-template-columns:minmax(0,1fr) 120px 170px 150px;gap:16px}}
.th{{padding:0 0 12px;border-bottom:3px solid #f2b705;font-size:18px;letter-spacing:3px;color:#f2b705;font-weight:700}}
.tr{{padding:{14 if len(card["rows"]) <= 5 else 8}px 0;border-bottom:2px solid #3a372d;font-size:{27 if len(card["rows"]) <= 5 else 25}px}} .r{{text-align:right}} .dim{{color:#a39b8a}} .b{{font-weight:700}}
.note{{margin:16px 72px 0;font-size:20px;color:#a39b8a}} .grow{{flex:1}}
.tot{{margin:0 72px 32px;display:flex;justify-content:space-between;align-items:flex-end}}
.tot span{{font-size:22px;letter-spacing:3px;color:#a39b8a}} .tot b{{font-family:Anton,Impact,sans-serif;font-weight:400;font-size:{190 if len(card["rows"]) <= 5 else 150}px;line-height:.85;color:#f2b705}}
.foot{{flex:none;background:#0d0c09;border-top:6px solid #b8421f;padding:18px 72px;display:flex;justify-content:space-between;align-items:center;font-size:18px}}
.brand{{display:flex;align-items:center;gap:16px}} .brand img{{width:58px;height:65px}}
.word{{font-family:Anton,Impact,sans-serif;font-size:34px;line-height:1;text-transform:uppercase}} .word span{{color:#f2b705}}
.url{{font-size:16px;letter-spacing:3px;color:#a39b8a;margin-top:4px}} .legal{{text-align:right;color:#a39b8a;line-height:1.5}}
</style></head><body><div class="card"><div class="bar0"></div>
<div class="head"><div class="mid"><div class="eb">{escape(card['eyebrow'])}</div><div class="sub">{sub_html(sub)}</div>
<h1 class="nm">{"<br>".join(escape(x) for x in lines)}</h1>
<div class="chip"><b>{escape(card['team'])}</b><span>{escape(card['pos'])} · {escape(card['nick'])}</span></div></div>{art}</div>
<p class="joke">{escape(card['joke'])}</p>
<div class="tbl"><div class="th">{head}</div>{body}</div>{note}
<div class="grow"></div>
<div class="tot"><span>{escape(card['big_label'])}</span><b>{card['big']}</b></div>
<div class="foot"><div class="brand"><img src="{_u('whoopsie.webp')}" alt=""><div><div class="word">Stars of <span>Sabotage</span></div><div class="url">STARSOFSABOTAGE.COM</div></div></div><div class="legal">Data: nflverse, CC BY 4.0<br>Not affiliated with the NFL</div></div>
</div></body></html>"""
