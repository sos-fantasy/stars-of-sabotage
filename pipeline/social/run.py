"""Scheduled social posting: build every card that is due now.

  python pipeline/social/run.py build --data live/data [--now 2026-11-16T09:05-05:00] [--card ID]
      Builds due cards. dry-run cards go to social/outbox/<id>/; live cards also
      get site/assets/social/auto/<id>.jpg and are listed in social/pending.json.
  python pipeline/social/run.py publish
      For each pending card: waits until its JPEG is live on the site, posts to
      every platform not yet done, records results in social/posted.json.

Any card that fails a check is skipped and the command exits 1, so GitHub emails
the owner. Nothing half-built is ever posted.
"""
from __future__ import annotations

import argparse
import json
import shutil
import sys
import time
import traceback
import urllib.request
from datetime import datetime, timezone
from pathlib import Path

import yaml

sys.path.insert(0, str(Path(__file__).resolve().parent))
import alerts  # noqa: E402
import card_html  # noqa: E402
import post_times as schedule  # noqa: E402
import awards  # noqa: E402
import compare  # noqa: E402
import dream  # noqa: E402
import leaders  # noqa: E402
import superstar  # noqa: E402
import team_chart  # noqa: E402
import top7  # noqa: E402

ROOT = Path(__file__).resolve().parents[2]
SOCIAL = ROOT / "social"
OUTBOX = SOCIAL / "outbox"
POSTED = SOCIAL / "posted.json"
PENDING = SOCIAL / "pending.json"
# Cards that crashed while building (not CardError). A failed card is skipped by later scheduled
# runs, so one broken card fails one run instead of every run for the 12-hour window (Dec 12-13,
# 2026: 50 failed runs on team-rb-2026-12-12-WAS). A manual run with --card or --retry-failed
# tries it again, and a success removes it from this log. Each entry keeps its GitHub issue number
# (alerts.py); --retry-failed skips cards whose issue the owner closed.
FAILED = SOCIAL / "failed.json"
AUTO = ROOT / "site" / "assets" / "social" / "auto"
SITE = "https://starsofsabotage.com/assets/social/auto/"


def _json(path: Path, default):
    return json.loads(path.read_text()) if path.exists() else default


def config() -> dict:
    return yaml.safe_load((SOCIAL / "config.yml").read_text())


def done_ids() -> set[str]:
    ids = set(_json(POSTED, {}).keys()) | set(_json(FAILED, {}).keys())
    if OUTBOX.exists():
        ids |= {p.name for p in OUTBOX.iterdir() if p.is_dir()}
    return ids


def build_card(slot: dict, data: dict, season: int) -> dict:
    if slot["type"] == "superstar":
        return superstar.build(data, season, slot["week"])
    if slot["type"] == "compare":
        return compare.build(data, season, slot["week"])
    if slot["type"] == "leaders":
        return leaders.build(data, season, slot["week"], slot["which"])
    if slot["type"] == "dream":
        return dream.build(data, season, slot["week"])
    if slot["type"] == "award":
        return awards.build(data, season, slot["week"], slot["award"])
    if slot["type"] == "team":
        return team_chart.build(data["depth"], slot["team"], slot["pos"], slot["day"], season)
    if slot["type"] == "game":
        game = next(g for g in data["games"] if g["game_id"] == slot["game_id"])
        return top7.game_card(data, game, season)
    return top7.wreckage_card(data, season, slot["week"])


def write_outbox(card: dict, mode: str) -> Path:
    from render import render_fit  # playwright only needed when building

    d = OUTBOX / card["id"]
    d.mkdir(parents=True, exist_ok=True)
    team, award = card["type"] == "team", card["type"] == "award"
    mod = {"team": team_chart, "award": awards, "dream": dream, "leaders": leaders,
           "compare": compare, "superstar": superstar}.get(card["type"])
    html = mod.card_html if mod else card_html.top_card
    trim = render_fit(lambda t: html(card, t), d / "card.jpg", height=getattr(mod, "HEIGHT", 1350),
                      trims=getattr(mod, "TRIMS", (0, 1, 2)))
    caps = mod.captions(card) if mod else top7.captions(card)
    for platform, text in caps.items():
        (d / f"{platform}.txt").write_text(text + "\n", encoding="utf-8")
    meta = {
        "id": card["id"], "type": card["type"], "season": card["season"], "week": card["week"],
        "status": card["status"], "mode": mode, "trim": trim,
        "built": datetime.now(timezone.utc).isoformat(timespec="seconds"),
        "rows": ([{"name": r["name"], "vals": r["vals"], "total": r["total"]} for r in card["rows"]] if team else
                 [{"stat": r[0], "n": r[1], "each": r[2], "pts": r[3]} for r in card["rows"]] if award else
                 [{"slot": r["slot"], "names": [x["name"] for x in r["picks"]], "pts": r["pts"]} for r in card["rows"]]
                 if card["type"] == "dream" else
                 [{"rank": r["rank"], "name": r["name"], "team": r["team"], "pts": r["pts"]} for r in card["rows"]]
                 if card["type"] == "leaders" else
                 [{"name": p["name"], "team": p["team"], "pts": p["pts"]} for p in (card["a"], card["b"])]
                 if card["type"] == "compare" else
                 [{"name": card["name"], "value": card["value"], "stat": card["stat"], "scope": card["scope"]}]
                 if card["type"] == "superstar" else
                 [{"rank": r["rank"], "name": r["name"], "team": r["team"], "pts": r["pts"]} for r in card["rows"]]),
    }
    if card.get("pair"):
        meta["pair"] = card["pair"]  # comparison cards: lets later weeks skip a pair already used
    (d / "meta.json").write_text(json.dumps(meta, indent=1) + "\n")
    return d


def team_charts(cfg: dict, depth: dict | None) -> dict | None:
    """Rotation settings for the nightly team charts, or None when they cannot run."""
    start = cfg.get("team_charts_start")
    if cfg["mode"].get("team", "off") == "off" or not start:
        return None
    if not depth:  # team charts are on but the data is missing: fail loudly, never skip quietly
        raise SystemExit("team charts are on but depth.json is missing from the data folder")
    from datetime import date
    return {"start": date.fromisoformat(str(start)), "order": team_chart.rotation(depth["teams"])}


def cmd_build(a) -> int:
    cfg = config()
    meta = json.loads((Path(a.data) / "meta.json").read_text())
    season = int(a.season or meta.get("season") or meta.get("current_season"))
    data = top7.load(Path(a.data), season)
    now = datetime.fromisoformat(a.now) if a.now else datetime.now(timezone.utc)
    data["dir"] = Path(a.data)  # Super Star reads records.json and past seasons' score files
    depth_file = Path(a.data) / "depth.json"
    data["depth"] = team_chart.load_depth(Path(a.data)) if depth_file.exists() else None
    all_slots = schedule.slots(data["games"], season, team_charts(cfg, data["depth"]),
                               awards_on=cfg["mode"].get("award", "off") != "off",
                               dream_on=cfg["mode"].get("dream", "off") != "off",
                               leaders_on=cfg["mode"].get("leaders", "off") != "off",
                               compare_on=cfg["mode"].get("compare", "off") != "off",
                               superstar_on=cfg["mode"].get("superstar", "off") != "off")
    failed = _json(FAILED, {})
    if a.card:
        todo = [s for s in all_slots if s["id"] == a.card]
        if not todo:  # a typo used to build nothing and pass quietly
            print(f"::error title=No card named {a.card}::Check the card ID. Failed cards are listed in "
                  f"social/failed.json, or tick Retry failed cards instead.")
            return 1
    elif a.retry_failed:
        todo = [s for s in all_slots if s["id"] in failed and alerts.is_open(failed[s["id"]].get("issue"))]
        if not todo:
            print("::notice title=Nothing to retry::No failed cards with an open issue.")
    else:
        todo = schedule.due(all_slots, now, done_ids())
    todo = [t for t in todo if cfg["mode"].get(t["type"], "off") != "off"]
    print(f"{now.isoformat(timespec='minutes')}: {len(todo)} card(s) due: {', '.join(t['id'] for t in todo) or 'none'}")
    if a.plan:
        import os
        if os.environ.get("GITHUB_OUTPUT"):
            with open(os.environ["GITHUB_OUTPUT"], "a") as f:
                f.write(f"due={len(todo)}\n")
        return 0
    failures, pending = 0, _json(PENDING, [])
    for slot in todo:
        mode = cfg["mode"].get(slot["type"], "off")
        if mode == "off":
            continue
        try:
            card = build_card(slot, data, season)
            d = write_outbox(card, mode)
            print(f"built {card['id']} ({mode}) -> {d.relative_to(ROOT)}")
            if card["id"] in failed:
                alerts.resolved(card["id"], failed.pop(card["id"]).get("issue"))
            if mode == "live":
                AUTO.mkdir(parents=True, exist_ok=True)
                shutil.copy(d / "card.jpg", AUTO / f"{card['id']}.jpg")
                if card["id"] not in pending:
                    pending.append(card["id"])
                pin_types = cfg.get("pinterest_types")  # evergreen types only (owner, Dec 1, 2026)
                if cfg.get("pinterest_feed") and (d / "pinterest.txt").exists() and (
                        not pin_types or card["type"] in pin_types):
                    import feed
                    pin = json.loads((d / "pinterest.txt").read_text(encoding="utf-8"))
                    feed.add({"id": card["id"], "title": pin["title"], "description": pin["description"],
                              "link": card.get("link") or feed.card_link(card["id"], card["season"], card["week"]),
                              "image": SITE + f"{card['id']}.jpg", "image_bytes": (d / "card.jpg").stat().st_size})
        except top7.CardError as e:
            # Data not ready (no final score yet) is normal early in the window: retry next hour.
            print(f"skip {slot['id']}: {e}")
            # Not failures: data still arriving, or an award nobody earned this week (no card).
            if not any(s in str(e) for s in ("no final score", "not all final", "missing", "nobody qualified")):
                failures += 1
        except Exception as e:
            traceback.print_exc()
            failures += 1
            entry = {**failed.get(slot["id"], {}), "error": f"{type(e).__name__}: {e}",
                     "at": now.astimezone(timezone.utc).isoformat(timespec="seconds")}
            alerts.annotate(slot["id"], entry["error"])
            failed[slot["id"]] = alerts.report(slot["id"], entry, slot.get("due"))
            print(f"FAILED {slot['id']}: logged to social/failed.json; scheduled runs skip it from now on")
    PENDING.write_text(json.dumps(pending, indent=1) + "\n") if pending else PENDING.unlink(missing_ok=True)
    FAILED.write_text(json.dumps(failed, indent=1) + "\n") if failed else FAILED.unlink(missing_ok=True)
    return 1 if failures else 0


def _live(url: str) -> bool:
    try:
        with urllib.request.urlopen(urllib.request.Request(url, method="HEAD"), timeout=20) as r:
            return r.status == 200 and "jpeg" in r.headers.get("Content-Type", "")
    except Exception:
        return False


# 2207052 and 2069019: Instagram / Facebook could not fetch the image. 2207003: Instagram timed out
# fetching it (Dec 28, 2026; the next run 15 minutes later posted it fine).
FETCH_ERRORS = ("2207052", "2069019", "2207003")


def _retry_fetch(post, label: str, tries: int = 3, pause: int = 60):
    """Instagram and Facebook sometimes cannot download a just-hosted image while Hostinger's cache
    warms. Instagram: subcode 2207052 (Nov 16, 2026). Facebook: code 324, subcode 2069019,
    "Missing or invalid image file", marked is_transient (Nov 23 and 26, 2026; the next run worked).
    Retry only those."""
    for n in range(1, tries + 1):
        try:
            return post()
        except SystemExit as e:
            if not any(code in str(e) for code in FETCH_ERRORS) or n == tries:
                raise
            print(f"{label}: image download failed on try {n}; retrying in {pause}s")
            time.sleep(pause)


def cmd_publish(a) -> int:
    import meta  # needs tokens in the environment

    pending, posted, cfg = _json(PENDING, []), _json(POSTED, {}), config()
    failures = 0
    # One wait budget for the whole run, not one per card. Dec 20, 2026: Hostinger took over 20
    # minutes to serve two new images; waiting 20 minutes per card ran into the job's 40-minute
    # limit, the run was cancelled, and both cards posted 42 minutes late on the next run.
    deadline = time.time() + a.wait
    for cid in list(pending):
        if all(pl in posted.get(cid, {}) for pl in cfg["platforms"]):
            print(f"{cid}: already posted on every platform; dropping from pending")
            pending.remove(cid)
            continue
        url = SITE + f"{cid}.jpg"
        # Instagram fetches the image itself, so wait for two good reads in a row (one check per
        # round). A single re-check right after one success failed on Nov 16 while the cache warmed.
        good = 0
        while good < 2 and time.time() < deadline:
            good = good + 1 if _live(url) else 0
            if good < 2:
                time.sleep(30)
        if good < 2:
            print(f"{cid}: image not live yet at {url}; will retry next run", flush=True)
            continue
        rec = posted.setdefault(cid, {})
        for platform in cfg["platforms"]:
            if platform in rec:
                continue
            cap_file = OUTBOX / cid / f"{platform}.txt"
            if not cap_file.exists():
                print(f"{cid} {platform}: no caption file (card built before {platform} was added); skipped")
                rec[platform] = {"skipped": "no caption"}
                continue
            caption = cap_file.read_text(encoding="utf-8").strip()
            try:
                if platform == "pinterest":
                    import pinterest
                    out = pinterest.publish_pinterest(url, json.loads(caption))
                else:
                    fn = {"instagram": meta.publish_instagram, "facebook": meta.publish_facebook}[platform]
                    out = _retry_fetch(lambda: fn(url, caption), f"{cid} {platform}")
                rec[platform] = out | {"at": datetime.now(timezone.utc).isoformat(timespec="seconds")}
            except SystemExit as e:
                print(f"{cid} {platform}: {e}")
                failures += 1
        if all(p in rec for p in cfg["platforms"]):
            pending.remove(cid)
        POSTED.write_text(json.dumps(posted, indent=1) + "\n")
    PENDING.write_text(json.dumps(pending, indent=1) + "\n") if pending else PENDING.unlink(missing_ok=True)
    return 1 if failures else 0


def main(argv=None) -> int:
    ap = argparse.ArgumentParser()
    sub = ap.add_subparsers(dest="cmd", required=True)
    b = sub.add_parser("build")
    b.add_argument("--data", required=True)
    b.add_argument("--season", type=int)
    b.add_argument("--now")
    b.add_argument("--card")
    b.add_argument("--retry-failed", action="store_true",
                   help="build every card in social/failed.json whose issue is still open")
    b.add_argument("--plan", action="store_true", help="only report what is due; build nothing")
    p = sub.add_parser("publish")
    p.add_argument("--wait", type=int, default=1200, help="seconds to wait for the image to go live")
    a = ap.parse_args(argv)
    return cmd_build(a) if a.cmd == "build" else cmd_publish(a)


if __name__ == "__main__":
    sys.exit(main())
