"""Social cards: math check, tie cut, stat lines, schedule. Hand-computed examples."""
import sys
from datetime import datetime
from pathlib import Path
from zoneinfo import ZoneInfo

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "pipeline" / "social"))
import post_times as schedule  # noqa: E402
import top7  # noqa: E402

CFG = top7.scoring()
ET = ZoneInfo("America/New_York")


def row(**kw):
    base = {f: 0 for f in [
        "n_incomplete", "n_sacks", "n_carries", "n_receptions", "n_targets", "n_fumbles", "n_fumbles_lost",
        "n_ints", "n_pick_sixes", "n_fg_missed", "n_pat_missed", "pts_incomplete", "pts_sacks", "pts_carries",
        "pts_receptions", "pts_fumble", "pts_fumble_lost", "pts_int", "pts_pick_six", "pts_kicking"]}
    base.update({"player_display_name": "Test Player", "position": "QB", "team": "WAS", "week": 10})
    base.update(kw)
    return base


def test_daniels_week10_adds_up():
    # Hand check: 10 inc x2 = 20, 2 INT x10 = 20, 1 sack x5 = 5, 11 carries x1 = 11. Total 56.
    r = row(n_incomplete=10, pts_incomplete=20, n_ints=2, pts_int=20, n_sacks=1, pts_sacks=5,
            n_carries=11, pts_carries=11, sabotage_pts=56)
    item = top7.player_item(r, CFG)
    assert item["pts"] == 56
    assert top7.stat_line(item) == "10 INC X2 · 2 INT X10 · 1 SACK X5 · 11 CARRIES X1"


def test_lost_fumble_and_pick_six_stack():
    # 1 fumble x7 + lost +10 = 17; 1 INT x10 + pick six +21 = 31. Total 48.
    r = row(n_fumbles=1, pts_fumble=7, n_fumbles_lost=1, pts_fumble_lost=10,
            n_ints=1, pts_int=10, n_pick_sixes=1, pts_pick_six=21, sabotage_pts=48)
    item = top7.player_item(r, CFG)
    assert top7.stat_line(item) == "1 INT X10 · 1 PICK SIX +21 · 1 FUMBLE X7 · 1 LOST +10"


def test_total_mismatch_refuses_the_card():
    # Milton's site card listed parts worth 83 against 93 points. A card like that must not build.
    r = row(n_incomplete=16, pts_incomplete=32, n_sacks=7, pts_sacks=35, n_fumbles=1, pts_fumble=7,
            n_carries=9, pts_carries=9, sabotage_pts=93)
    with pytest.raises(top7.CardError):
        top7.player_item(r, CFG)


def test_part_points_must_match_rule():
    r = row(n_incomplete=3, pts_incomplete=5, sabotage_pts=5)  # 3 x 2 is 6, not 5
    with pytest.raises(top7.CardError):
        top7.player_item(r, CFG)


def test_points_allowed_buckets():
    assert top7.bucket_points(0, CFG) == 0
    assert top7.bucket_points(24, CFG) == 28
    assert top7.bucket_points(35, CFG) == 42
    d = {"team": "NYG", "points_allowed": 24, "pa_bucket": "21-27", "sabotage_pts": 21}
    with pytest.raises(top7.CardError):
        top7.defense_item(d, CFG)


def _items(scores):
    return [{"name": f"P{i}", "pts": p} for i, p in enumerate(scores)]


def test_cut_never_ends_on_a_split_tie():
    # 7th and 8th both 20: the list shrinks to the top 6.
    out = top7.cut_top(_items([60, 50, 40, 35, 30, 25, 20, 20, 10]))
    assert [x["pts"] for x in out] == [60, 50, 40, 35, 30, 25]
    # Ties inside the list share a rank.
    out = top7.cut_top(_items([56, 47, 28, 28, 27, 25, 24, 16]))
    assert [x["rank"] for x in out] == ["1", "2", "T-3", "T-3", "5", "6", "7"]


def test_cut_floor_keeps_a_big_tie():
    # Shrinking would leave 3 rows (below the floor of 5), so the tie is kept, capped at 9 rows.
    out = top7.cut_top(_items([90, 80, 70, 20, 20, 20, 20, 20, 5]))
    assert len(out) == 8 and out[-1]["rank"] == "T-4"


def g(gid, day, t, week=10, home="NYG", away="WAS"):
    return {"game_id": gid, "gameday": day, "gametime": t, "week": week, "home_team": home, "away_team": away}


def test_schedule_slots():
    games = [
        g("thu", "2026-11-12", "20:15"),
        g("sun1", "2026-11-15", "13:00", home="DAL", away="PHI"),
        g("sun2", "2026-11-15", "16:25", home="SF", away="LA"),
        g("snf", "2026-11-15", "20:20", home="KC", away="BUF"),
        g("mnf", "2026-11-16", "20:15", home="GB", away="CHI"),
    ]
    by = {s["id"]: s["due"] for s in schedule.slots(games, 2026)}
    assert by["game-thu"] == datetime(2026, 11, 13, 9, tzinfo=ET)
    assert by["game-snf"] == datetime(2026, 11, 16, 13, tzinfo=ET)
    assert by["game-mnf"] == datetime(2026, 11, 17, 9, tzinfo=ET)
    assert by["wreckage-2026-10"] == datetime(2026, 11, 16, 9, tzinfo=ET)
    assert "game-sun1" not in by and "game-sun2" not in by


def test_thanksgiving_games_spaced_an_hour_apart():
    games = [g("t1", "2026-11-26", "12:30", 12), g("t2", "2026-11-26", "16:30", 12), g("t3", "2026-11-26", "20:20", 12)]
    hours = sorted(s["due"].hour for s in schedule.slots(games, 2026))
    assert hours == [9, 10, 11]


def test_due_window_and_done():
    s = [{"id": "a", "due": datetime(2026, 11, 13, 9, tzinfo=ET)}]
    assert schedule.due(s, datetime(2026, 11, 13, 9, 5, tzinfo=ET), set()) == s
    assert schedule.due(s, datetime(2026, 11, 13, 8, 55, tzinfo=ET), set()) == []
    assert schedule.due(s, datetime(2026, 11, 13, 21, 5, tzinfo=ET), set()) == []
    assert schedule.due(s, datetime(2026, 11, 13, 9, 5, tzinfo=ET), {"a"}) == []


def test_captions_have_no_link_text_rules():
    card = {"type": "game", "rows": [{"rank": "1", "name": "A", "team": "WAS", "pts": 9}] * 7,
            "matchup": "Commanders 24, Giants 21", "week": 10,
            "status": "provisional", "blurb": "Line."}
    caps = top7.captions(card)
    assert "link in bio" in caps["instagram"] and "https://" not in caps["instagram"]
    assert "https://starsofsabotage.com" in caps["facebook"]
    assert "—" not in caps["instagram"] + caps["facebook"]  # house style: no em dashes


def test_pinterest_caption_fits_limits_and_names_every_row():
    import json
    import pinterest
    rows = [{"rank": "1", "name": "Jayden Daniels", "team": "WAS", "pts": 56},
            {"rank": "2", "name": "Jaxson Dart", "team": "NYG", "pts": 47}]
    card = {"type": "game", "rows": rows, "matchup": "Commanders 24, Giants 21", "week": 10,
            "status": "provisional", "blurb": "Line."}
    pin = json.loads(top7.captions(card)["pinterest"])
    assert pin["title"] == "Top 2 fantasy football saboteurs from Commanders 24, Giants 21 (week 10)"
    assert ":" not in pin["title"]  # house style: no colon titles
    assert "1. Jayden Daniels WAS 56; 2. Jaxson Dart NYG 47" in pin["alt_text"]
    assert pin["link"] == "https://starsofsabotage.com/"
    out = pinterest.pin_fields(pin | {"description": "x" * 600})
    assert len(out["description"]) == 500 and len(out["title"]) <= 100


def test_pinterest_refuses_empty_fields():
    import pinterest
    with pytest.raises(SystemExit):
        pinterest.pin_fields({"title": " ", "description": "d", "alt_text": "a"})


def test_pinterest_feed_rules(tmp_path, monkeypatch):
    import xml.dom.minidom
    import feed
    monkeypatch.setattr(feed, "ITEMS", tmp_path / "items.json")
    monkeypatch.setattr(feed, "XML", tmp_path / "pinterest.xml")
    item = {"id": "game-2026_10_PIT_CIN", "title": "Top 7 & more", "description": "<Line>",
            "link": feed.card_link("game-2026_10_PIT_CIN", 2026, 10),
            "image": "https://starsofsabotage.com/assets/social/auto/game-2026_10_PIT_CIN.jpg", "image_bytes": 1000}
    assert item["link"] == "https://starsofsabotage.com/?season=2026&from=10&to=10&card=game-2026_10_PIT_CIN"
    assert feed.add(dict(item)) is True
    assert feed.add(dict(item)) is False  # same card never listed twice
    doc = xml.dom.minidom.parse(str(tmp_path / "pinterest.xml"))  # escaped, well-formed
    assert doc.getElementsByTagName("title")[1].firstChild.data == "Top 7 & more"
    with pytest.raises(ValueError):  # Pinterest rejects links off the claimed domain
        feed.add(dict(item, id="x", link="https://instagram.com/p/abc"))


def test_one_liner_facts_cover_every_point():
    # Daniel Jones, week 10: 11 inc x2 = 22, 2 INT x10 = 20, pick six +21, 1 sack x5 = 5,
    # 1 fumble x7 = 7, 5 carries = 5. Total 80. Every stat must appear in the sentence.
    r = row(n_incomplete=11, pts_incomplete=22, n_ints=2, pts_int=20, n_pick_sixes=1, pts_pick_six=21,
            n_sacks=1, pts_sacks=5, n_fumbles=1, pts_fumble=7, n_carries=5, pts_carries=5, sabotage_pts=80)
    item = top7.player_item(r, CFG)
    assert top7.fact_words(item) == ("2 interceptions (1 a pick six), 11 incompletions, 1 fumble, "
                                     "1 sack and 5 carries")


def test_lost_fumble_and_single_pick_six_wording():
    r = row(n_fumbles=1, pts_fumble=7, n_fumbles_lost=1, pts_fumble_lost=10,
            n_ints=1, pts_int=10, n_pick_sixes=1, pts_pick_six=21, sabotage_pts=48)
    item = top7.player_item(r, CFG)
    assert top7.fact_words(item) == "1 interception (returned for a touchdown) and 1 fumble (lost)"


def test_instagram_fetch_failure_is_retried_but_other_errors_are_not(monkeypatch):
    import importlib.util  # pipeline/run.py (site build) shares the name, so load the social one by path
    spec = importlib.util.spec_from_file_location(
        "social_run", Path(__file__).resolve().parents[1] / "pipeline" / "social" / "run.py")
    run = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(run)
    monkeypatch.setattr(run.time, "sleep", lambda s: None)
    calls = []
    def flaky():
        calls.append(1)
        if len(calls) < 2:
            raise SystemExit('HTTP 400 {"error_subcode": 2207052}')
        return {"id": "1"}
    assert run._retry_fetch(flaky, "t") == {"id": "1"} and len(calls) == 2
    fb = []
    def fb_flaky():
        fb.append(1)
        if len(fb) < 3:
            raise SystemExit('HTTP 400 {"error": {"code": 324, "error_subcode": 2069019, "is_transient": true}}')
        return {"id": "2"}
    assert run._retry_fetch(fb_flaky, "t") == {"id": "2"} and len(fb) == 3
    def bad():
        raise SystemExit("HTTP 400 invalid token")
    with pytest.raises(SystemExit):
        run._retry_fetch(bad, "t")


def test_publish_never_reposts_a_logged_card(tmp_path, monkeypatch):
    # Nov 16, 2026: a run still listed wreckage-2026-10 as pending after another run had posted it.
    import importlib.util, json as _j, types
    spec = importlib.util.spec_from_file_location(
        "social_run2", Path(__file__).resolve().parents[1] / "pipeline" / "social" / "run.py")
    run = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(run)
    pending, posted = tmp_path / "pending.json", tmp_path / "posted.json"
    pending.write_text('["wreckage-2026-10"]')
    posted.write_text(_j.dumps({"wreckage-2026-10": {"instagram": {"id": "1"}, "facebook": {"id": "2"}}}))
    monkeypatch.setattr(run, "PENDING", pending)
    monkeypatch.setattr(run, "POSTED", posted)
    monkeypatch.setattr(run, "config", lambda: {"platforms": ["instagram", "facebook"]})
    monkeypatch.setattr(run, "_live", lambda url: pytest.fail("should not even check the image"))
    def boom(*a):
        pytest.fail("posted twice")
    monkeypatch.setitem(sys.modules, "meta", types.SimpleNamespace(publish_instagram=boom, publish_facebook=boom))
    assert run.cmd_publish(types.SimpleNamespace(wait=0)) == 0
    assert not pending.exists()  # dropped from the queue


def _depth():
    # Bears RBs, weeks 1-3 and 5 (bye week 4). Rows: [week, carries, targets, snap %, pts, played].
    def u(*c):
        return [[w, n, 0, 50, n, 1] for w, n in zip([1, 2, 3, 5], c)]
    return {"week": 6, "teams": {
        "CHI": {"games": [1, 2, 3, 5], "RB": [
            {"id": "a", "name": "Starter", "rank": 1}, {"id": "b", "name": "Backup", "rank": 2},
            {"id": "c", "name": "Third", "rank": 3}, {"id": "d", "name": "Fourth", "rank": 4},
            {"id": "e", "name": "Fifth", "rank": 5}],
            "usage": {"a": u(18, 16, 20, 9), "b": u(10, 10, 30, 0), "c": u(0, 4, 5, 13), "d": u(0, 0, 0, 1),
                      "e": u(0, 0, 0, 0)}},
        "SF": {}, "BUF": {}, "CIN": {}}}


def test_team_chart_matches_site_rules():
    import team_chart as tc
    from datetime import date
    c = tc.build(_depth(), "CHI", "RB", date(2026, 12, 2), 2026)
    # Top 4 by season total (57, 50, 22, 1; Fifth has 0), shown in depth chart order.
    assert [r["name"] for r in c["rows"]] == ["Starter", "Backup", "Third", "Fourth"]
    assert c["left"] == 1 and c["byes"] == [4] and c["weeks"] == [1, 2, 3, 5]
    s = c["rows"][0]  # 18+16+20+9 = 63; last 3 = (16+20+9)/3 = 15.0; last game 9
    assert (s["total"], s["last3"], s["last"]) == (63, 15.0, 9)
    caps = tc.captions(c)
    assert caps["instagram"].startswith("Starter leads the Bears running backs with 63 carries in 4 games.")
    assert "Bye: week 4." in caps["facebook"] and "—" not in caps["instagram"] + caps["facebook"]
    assert c["id"] == "team-rb-2026-12-02-CHI" and c["link"].endswith("depth.html?team=CHI")


def test_team_rotation_and_times():
    import team_chart as tc
    from datetime import date
    order = tc.rotation(["CIN", "SF", "BUF", "CHI"])
    assert order == ["SF", "CHI", "CIN", "BUF"]  # 49ers, Bears, Bengals, Bills
    start = date(2026, 12, 1)
    assert [tc.team_for(date(2026, 12, d), start, order) for d in (1, 2, 5)] == ["SF", "CHI", "SF"]
    games = [g("x", "2026-12-02", "20:15", 13)]
    s = {x["id"]: x["due"] for x in schedule.slots(games, 2026, {"start": start, "order": order})}
    assert s["team-rb-2026-12-01-SF"] == datetime(2026, 12, 1, 17, tzinfo=ET)
    assert s["team-wr-2026-12-01-SF"] == datetime(2026, 12, 1, 19, tzinfo=ET)
    assert s["team-te-2026-12-02-CHI"] == datetime(2026, 12, 2, 21, tzinfo=ET)
    assert "team-rb-2026-12-04-BUF" not in s  # nothing after the day following the last game


def _award_data():
    def p(name, pos, team, opp, **kw):
        r = row(player_display_name=name, position=pos, team=team, opponent_team=opp, week=11,
                player_id=name, **kw)
        return r
    scores = [
        # 19 inc x2 = 38, 1 INT x10 = 10, pick six +21, 5 sacks x5 = 25, 4 carries = 4. Total 98.
        p("Fernando Mendoza", "QB", "LV", "DEN", n_incomplete=19, pts_incomplete=38, n_ints=1, pts_int=10,
          n_pick_sixes=1, pts_pick_six=21, n_sacks=5, pts_sacks=25, n_carries=4, pts_carries=4, sabotage_pts=98),
        # 1 fumble 7 + lost 10 + 13 carries + 4 catches x2 = 8. Total 38.
        p("Derrick Henry", "RB", "BAL", "PIT", n_fumbles=1, pts_fumble=7, n_fumbles_lost=1, pts_fumble_lost=10,
          n_carries=13, pts_carries=13, n_receptions=4, pts_receptions=8, sabotage_pts=38),
        # 2 fumbles x7 = 14 + 1 lost 10 = 24 fumble points; 3 catches x2 = 6. Total 30.
        p("LaJohntay Wester", "WR", "BAL", "PIT", n_fumbles=2, pts_fumble=14, n_fumbles_lost=1, pts_fumble_lost=10,
          n_receptions=3, pts_receptions=6, sabotage_pts=30),
        # Missed PAT 16 + missed FG from 45 (14). Kicking 30.
        p("Spencer Shrader", "K", "IND", "KC", n_fg_missed=1, n_pat_missed=1, pts_kicking=30, sabotage_pts=30),
    ]
    defense = [{"team": "TEN", "opponent": "DAL", "week": 11, "points_allowed": 51, "pa_bucket": "35+", "sabotage_pts": 42},
               {"team": "NYG", "opponent": "WAS", "week": 11, "points_allowed": 17, "pa_bucket": "14-20", "sabotage_pts": 21}]
    games = [{"game_id": "x", "week": 11, "gameday": "2026-11-23", "gametime": "20:15", "home_team": "TB",
              "away_team": "CAR", "home_score": 20, "away_score": 10}]
    return {"scores": scores, "defense": defense, "games": games, "meta": {"weeks": []}}


def test_award_cards_hand_checked():
    import awards
    d = _award_data()
    s = awards.build(d, 2026, 11, "saboteur")
    assert s["name"] == "Fernando Mendoza" and s["big"] == 98 and sum(r[3] for r in s["rows"]) == 98
    assert [r[0] for r in s["rows"]] == ["Incompletions", "Interception", "Pick six", "Sacks taken", "Carries"]
    assert "Mendoza" in s["joke"] and "19 incompletions" not in s["joke"]  # numbers live in the table
    n = awards.build(d, 2026, 11, "nonqb")  # Saboteur is a QB, so the site's non-QB pick: Henry (38)
    assert n["name"] == "Derrick Henry" and n["big"] == 38
    b = awards.build(d, 2026, 11, "butterfingers")
    assert b["name"] == "LaJohntay Wester" and b["big"] == 24 and b["total"] == 30
    k = awards.build(d, 2026, 11, "kicker")  # FG 30 - 16 for the PAT = 14
    assert k["rows"] == [("Missed field goal", 1, "x 14", 14), ("Missed extra point", 1, "x 16", 16)] and k["big"] == 30
    assert "tidy day" not in k["text"].lower()
    df = awards.build(d, 2026, 11, "defense")
    assert df["name"] == "Titans defense" and df["rows"] == [("Points allowed", 51, "35+", 42)]
    caps = awards.captions(b)
    assert caps["instagram"].startswith("LaJohntay Wester (BAL) wins the Butterfingers Award for week 11.")
    assert "—" not in "".join(caps.values())


def test_award_skips_and_schedule():
    import awards
    d = _award_data()
    d["scores"] = [r for r in d["scores"] if r["player_display_name"] != "LaJohntay Wester"]
    with pytest.raises(top7.CardError, match="nobody qualified"):  # no one with 2+ fumbles
        awards.build(d, 2026, 11, "butterfingers")
    d["games"][0]["home_score"] = None
    with pytest.raises(top7.CardError, match="not all final"):
        awards.build(d, 2026, 11, "saboteur")
    due = {s["id"]: s["due"] for s in awards.slots(_award_data()["games"], 2026)}
    assert due["award-saboteur-2026-11"] == datetime(2026, 11, 24, 13, tzinfo=ET)   # Tuesday 1 PM
    assert due["award-nonqb-2026-11"] == datetime(2026, 11, 25, 9, tzinfo=ET)
    assert due["award-butterfingers-2026-11"] == datetime(2026, 11, 25, 13, tzinfo=ET)
    assert due["award-kicker-2026-11"] == datetime(2026, 11, 26, 9, tzinfo=ET)
    assert due["award-defense-2026-11"] == datetime(2026, 11, 26, 13, tzinfo=ET)


def test_dream_wreck_lineup_hand_checked():
    import dream

    def P(i, pos, pts, team="AAA"):
        return {"id": i, "name": i, "team": team, "pos": pos, "pts": pts}
    players = [P("Q1", "QB", 98), P("Q2", "QB", 96), P("Q3", "QB", 30),
               P("R1", "RB", 38), P("R2", "RB", 37), P("R3", "RB", 34), P("R4", "RB", 20),
               P("W1", "WR", 32), P("W2", "WR", 24), P("W3", "WR", 24, "BBB"), P("T1", "TE", 19), P("T2", "TE", 5),
               P("K1", "K", 24, "IND"), P("K2", "K", 24, "MIN")]
    defs = [{"name": "Titans", "team": "TEN", "pts": 42, "points_allowed": 51},
            {"name": "Jets", "team": "NYJ", "pts": 42, "points_allowed": 38}]
    rows = dream.lineup(players, defs)
    got = [(r["slot"], [p["name"] for p in r["picks"]], r["pts"]) for r in rows]
    assert got == [
        ("QB", ["Q1"], 98), ("RB", ["R1"], 38), ("RB", ["R2"], 37), ("WR", ["W1"], 32),
        ("WR", ["W2", "W3"], 24),              # tie for WR2: both shown
        ("TE", ["T1"], 19),
        ("FLEX", ["R3"], 34),                   # filled before SUPERFLEX: best remaining W/R/T
        ("SUPERFLEX", ["Q2"], 96),              # best remaining Q/W/R/T
        ("K", ["K1", "K2"], 24),                # tie: both shown
        ("DEF", ["Titans"], 42),                # tie: more points allowed (51 over 38)
    ]
    # 98+38+37+32+24+19+34+96+24+42 = 444
    assert sum(r[2] for r in got) == 444


def test_dream_wreck_due_wednesday_noon():
    import dream
    games = [{"week": 12, "gameday": "2026-11-30", "gametime": "20:15"}]
    assert dream.slot(games, 2026)[0]["due"] == datetime(2026, 12, 2, 12, tzinfo=ET)


def test_leaderboard_totals_rotation_and_times():
    import leaders
    d = {"scores": [], "defense": [], "meta": {"weeks": []},
         "games": [{"game_id": "g", "week": w, "gameday": day, "gametime": "20:15", "home_team": "A", "away_team": "B",
                    "home_score": 1, "away_score": 0} for w, day in ((1, "2026-09-14"), (2, "2026-09-21"))]}
    # Season totals: player a 30 + 25 = 55 over two weeks; week 3 is ignored.
    for pid, wk, inc in [("a", 1, 15), ("a", 2, 10), ("a", 3, 50), ("b", 1, 20), ("c", 2, 12), ("d", 1, 11),
                         ("e", 2, 9), ("f", 1, 8)]:
        d["scores"].append(row(player_id=pid, player_display_name=pid.upper(), week=wk, n_incomplete=inc,
                               pts_incomplete=inc * 2, sabotage_pts=inc * 2))
    cat = next(c for c in leaders.CATEGORIES if c[0] == "incompletions")
    got = {x["name"]: x["pts"] for x in leaders.totals(d, 2, cat)}
    assert got == {"A": 25, "B": 20, "C": 12, "D": 11, "E": 9, "F": 8}
    pts = next(c for c in leaders.CATEGORIES if c[0] == "saboteurs")
    assert {x["name"]: x["pts"] for x in leaders.totals(d, 2, pts)}["A"] == 50
    # Rotation: Tuesday and Saturday take consecutive categories and never repeat within a week.
    assert leaders.category(1, "tue")[0] == "saboteurs" and leaders.category(1, "sat")[0] == "incompletions"
    assert leaders.category(2, "tue")[0] == "rb"
    due = {s["id"]: s["due"] for s in leaders.slots(d["games"], 2026)}
    assert due["leaders-tue-2026-01"] == datetime(2026, 9, 15, 12, tzinfo=ET)   # Tuesday noon
    assert due["leaders-sat-2026-01"] == datetime(2026, 9, 19, 13, tzinfo=ET)   # Saturday 1 PM


def test_comparison_pair_is_stable_and_never_repeats():
    import compare
    top10 = [{"id": f"p{i}", "rank": i + 1, "name": f"P{i}"} for i in range(10)]
    a, b = compare.choose(top10, "2026-9-QB", set())
    again = compare.choose(top10, "2026-9-QB", set())
    assert (a["id"], b["id"]) == (again[0]["id"], again[1]["id"])        # same pair on a re-run
    assert a["rank"] < b["rank"]                                          # higher-ranked player on the left
    other = compare.choose(top10, "2026-9-QB", {frozenset((a["id"], b["id"]))})
    assert {other[0]["id"], other[1]["id"]} != {a["id"], b["id"]}         # a used pair is skipped
    used = {frozenset(p) for p in __import__("itertools").combinations([x["id"] for x in top10], 2)}
    with pytest.raises(top7.CardError):
        compare.choose(top10, "2026-9-QB", used)
    games = [{"week": 12, "gameday": "2026-11-30"}]
    assert compare.slots(games, 2026)[0]["due"] == datetime(2026, 12, 6, 9, tzinfo=ET)  # Sunday 9 AM


def test_comparison_season_lines_hand_checked():
    import compare
    d = {"scores": [
        # Willis-like: week 1 10 inc (20) + 3 sacks (15) = 35; week 2 5 inc (10) + 1 fumble lost (7+10) = 27.
        row(player_id="w", player_display_name="W", position="QB", week=1, n_incomplete=10, pts_incomplete=20,
            n_sacks=3, pts_sacks=15, sabotage_pts=35),
        row(player_id="w", player_display_name="W", position="QB", week=2, n_incomplete=5, pts_incomplete=10,
            n_fumbles=1, pts_fumble=7, n_fumbles_lost=1, pts_fumble_lost=10, sabotage_pts=27),
        row(player_id="r", player_display_name="R", position="QB", week=1, n_incomplete=20, pts_incomplete=40,
            sabotage_pts=40)]}
    lines = {x["name"]: x for x in compare.season_lines(d, 2, "QB")}
    w = lines["W"]
    assert (w["pts"], w["games"], w["n_incomplete"], w["n_sacks"], w["n_fumbles_lost"], w["rank"]) == (62, 2, 15, 3, 1, 1)
    assert lines["R"]["rank"] == 2


def _records():
    rec = lambda v, name: {"scope": "game", "value": v, "unit": "points", "tied": 1, "text": f"{name} line.",
                           "holders": [{"name": name, "team": "DET", "season": 2017, "week": 6, "opp": "NO", "games": None}]}
    return {"stats": [
        {"stat": "sabotage_pts", "label": "Total Sabotage points", "records": [rec(187, "Matthew Stafford"),
                                                                                {**rec(1367, "Jameis Winston"), "scope": "season"}]},
        {"stat": "n_ints", "label": "Interceptions thrown", "records": [rec(7, "Ty Detmer"),
                                                                        {**rec(30, "Jameis Winston"), "scope": "season"}]}],
        "alerts": []}


def test_superstar_rotation_and_record_takeover():
    import superstar
    r = _records()
    assert [superstar.pick(r, w)[1]["value"] for w in (1, 2, 3, 4, 5)] == [187, 1367, 7, 30, 187]  # one a week, wraps
    r["alerts"] = [{"week": 4, "kind": "broken", "stat": "sabotage_pts", "scope": "season", "title": "Record broken",
                    "text": "New!"}]
    s, rec, alert = superstar.pick(r, 4)
    assert rec["value"] == 1367 and alert["text"] == "New!"   # a record broken that week takes the slot
    assert superstar.pick(r, 3)[2] is None                    # other weeks keep the rotation
    # Tied records are skipped (owner, Dec 1, 2026): in the rotation and as a tied-this-week alert.
    r["stats"][1]["records"][0]["tied"] = 2                   # Detmer's 7 is now shared
    assert [superstar.pick(r, w)[1]["value"] for w in (1, 2, 3, 4)][:3] == [187, 1367, 30]
    r["alerts"] = [{"week": 2, "kind": "tied", "stat": "n_ints", "scope": "game", "title": "Record tied", "text": "x"}]
    assert superstar.pick(r, 2)[2] is None
    s, rec, _ = superstar.pick(r, 1)
    assert superstar.WHAT[s["stat"]] == "SABOTAGE POINTS"


def test_superstar_chips_add_up(tmp_path):
    import json as _j
    import superstar
    cols = ["player_id", "player_display_name", "position", "team", "opponent_team", "week", "n_incomplete", "n_sacks",
            "n_carries", "n_receptions", "n_targets", "n_fumbles", "n_fumbles_lost", "n_ints", "n_pick_sixes",
            "n_fg_missed", "n_pat_missed", "pts_incomplete", "pts_sacks", "pts_carries", "pts_receptions", "pts_fumble",
            "pts_fumble_lost", "pts_int", "pts_pick_six", "pts_kicking", "sabotage_pts"]
    # Stafford 2017 week 6: 27 inc x2 = 54, 3 INT x10 = 30, 2 pick sixes +21 = 42, 5 sacks x5 = 25,
    # 2 fumbles x7 = 14, 2 lost +10 = 20, 2 carries = 2. Total 187. Kevin Hogan that week: 117.
    staff = {"player_id": "s", "player_display_name": "Matthew Stafford", "position": "QB", "team": "DET",
             "opponent_team": "NO", "week": 6, "n_incomplete": 27, "n_sacks": 5, "n_carries": 2, "n_receptions": 0,
             "n_targets": 0, "n_fumbles": 2, "n_fumbles_lost": 2, "n_ints": 3, "n_pick_sixes": 2, "n_fg_missed": 0,
             "n_pat_missed": 0, "pts_incomplete": 54, "pts_sacks": 25, "pts_carries": 2, "pts_receptions": 0,
             "pts_fumble": 14, "pts_fumble_lost": 20, "pts_int": 30, "pts_pick_six": 42, "pts_kicking": 0,
             "sabotage_pts": 187}
    hogan = {**{c: 0 for c in cols}, "player_id": "h", "player_display_name": "Kevin Hogan", "position": "QB",
             "team": "CLE", "opponent_team": "HOU", "week": 6, "n_incomplete": 50, "pts_incomplete": 100,
             "n_carries": 17, "pts_carries": 17, "sabotage_pts": 117}
    (tmp_path / "scores-2017.json").write_text(_j.dumps({"cols": cols, "rows": [[r[c] for c in cols] for r in (staff, hogan)]}))
    stat, rec = _records()["stats"][0], _records()["stats"][0]["records"][0]
    chips, fact = superstar._chips(tmp_path, stat, rec, rec["holders"][0])
    assert sum(c[2] for c in chips) == 187
    assert fact == "Stafford finished 70 ahead of Kevin Hogan (117), the next best that week."


def test_pin_titles_keyword_first_and_within_limits():
    import leaders
    assert top7.fit_names("Most fumbles in the NFL 2026, ", ["Tyler Shough", "Bo Nix", "Deshaun Watson"],
                          " lead through week 11") == "Most fumbles in the NFL 2026, Tyler Shough, Bo Nix and Deshaun Watson lead through week 11"
    long = top7.fit_names("x" * 80, ["Aaaaaaaaaaaa", "Bbbbbbbbbbbb", "Cccccccccccc"], " zz")
    assert len(long) <= 100 and long.endswith("Aaaaaaaaaaaa zz")          # drops names to fit 100
    for kw in leaders.PIN_KW.values():
        assert ":" not in kw and len(kw) < 45
    assert not any(kw.startswith("Worst fantasy") for kw in leaders.PIN_KW.values())


def test_pinterest_feed_only_evergreen_types():
    cfg = yaml_cfg()
    assert set(cfg["pinterest_types"]) == {"superstar", "leaders", "team", "dream"}


def yaml_cfg():
    import yaml
    return yaml.safe_load((Path(__file__).resolve().parents[1] / "social" / "config.yml").read_text())


# Dec 14, 2026: team-rb-2026-12-12-WAS overflowed at every trim level and failed 50 runs in a row.
# Commanders running back carries from depth.json, weeks 1-14 (bye week 7).
WAS_WEEKS = [1, 2, 3, 4, 5, 6, 8, 9, 10, 11, 12, 13, 14]
WAS_RB = {
    "jcm": ("Jacory Croskey-Merritt", [16, 12, 19, 9, 11, 0, 0, 0, 0, 13, 12, 14, 17]),
    "ekeler": ("Austin Ekeler", [0, 0, 0, 4, 3, 1, 8, 8, 9, 7, 6, 2, 5]),
    "white": ("Rachaad White", [7, 7, 8, 0, 7, 7, 11, 7, 11, 0, 4, 0, 5]),
    "henry": ("Robert Henry Jr.", [0, 0, 0, 0, 0, 0, 0, 0, 2, 0, 0, 0, 0]),
    "mcnichols": ("Jeremy McNichols", [0, 0, 0, 0, 0, 5, 5, 0, 0, 0, 0, 0, 0]),
}


def _was_depth():
    usage = {k: [[w, c, 0, 50, 0, True] for w, c in zip(WAS_WEEKS, vals)] for k, (_, vals) in WAS_RB.items()}
    rb = [{"id": k, "name": name, "rank": i + 1} for i, (k, (name, _)) in enumerate(WAS_RB.items())]
    return {"week": 15, "teams": {"WAS": {"games": WAS_WEEKS, "RB": rb, "usage": usage}}}


def test_commanders_rb_card_numbers():
    import team_chart as tc
    from datetime import date
    c = tc.build(_was_depth(), "WAS", "RB", date(2026, 12, 12), 2026)
    # Totals: Croskey-Merritt 16+12+19+9+11+13+12+14+17 = 123; White 7+7+8+7+7+11+7+11+4+5 = 74;
    # Ekeler 4+3+1+8+8+9+7+6+2+5 = 53; McNichols 5+5 = 10; Henry 2 (left off, 5th).
    # Shown in depth chart order, not total order.
    assert [(r["name"], r["total"]) for r in c["rows"]] == [
        ("Jacory Croskey-Merritt", 123), ("Austin Ekeler", 53), ("Rachaad White", 74), ("Jeremy McNichols", 10)]
    assert c["left"] == 1 and c["byes"] == [7]
    jcm = c["rows"][0]  # last 3 = (12+14+17)/3 = 14.33 -> 14.3; last game 17
    assert (jcm["last3"], jcm["last"]) == (14.3, 17)


def test_team_chart_trim3_drops_only_the_legend():
    import team_chart as tc
    from datetime import date
    c = tc.build(_was_depth(), "WAS", "RB", date(2026, 12, 12), 2026)
    assert tc.TRIMS == (0, 1, 2, 3)
    t2, t3 = tc.card_html(c, 2), tc.card_html(c, 3)
    assert 'class="legend"' in t2 and 'class="legend"' not in t3
    # The table still names every player with the color dot, so nothing is lost.
    for r in c["rows"]:
        assert r["name"] in t3.split("<table>")[1] and r["color"] in t3.split("<table>")[1]


def test_commanders_rb_card_fits(tmp_path):
    pytest.importorskip("playwright")
    import team_chart as tc
    from datetime import date
    from render import render_fit
    c = tc.build(_was_depth(), "WAS", "RB", date(2026, 12, 12), 2026)
    try:
        level = render_fit(lambda t: tc.card_html(c, t), tmp_path / "card.jpg", trims=tc.TRIMS)
    except Exception as e:  # no Chromium on this machine (the scoring test step installs none)
        if "Executable doesn't exist" in str(e):
            pytest.skip("Chromium not installed")
        raise
    assert level == 3 and (tmp_path / "card.jpg").exists()


def _social_run():
    import importlib.util
    # Loaded by path: pipeline/run.py is also named "run".
    spec = importlib.util.spec_from_file_location(
        "social_run", Path(__file__).resolve().parents[1] / "pipeline" / "social" / "run.py")
    run = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(run)
    return run


def test_crashed_card_fails_once_then_is_skipped(tmp_path, monkeypatch):
    import argparse
    run = _social_run()
    social = tmp_path / "social"
    social.mkdir()
    for name, path in [("FAILED", "failed.json"), ("POSTED", "posted.json"), ("PENDING", "pending.json")]:
        monkeypatch.setattr(run, name, social / path)
    monkeypatch.setattr(run, "OUTBOX", social / "outbox")
    monkeypatch.setattr(run, "ROOT", tmp_path)
    (tmp_path / "meta.json").write_text('{"season": 2026}')
    due = datetime(2026, 12, 12, 17, tzinfo=ET)
    slot = {"id": "team-rb-2026-12-12-WAS", "type": "team", "due": due}
    monkeypatch.setattr(run, "config", lambda: {"mode": {"team": "live"}})
    monkeypatch.setattr(run.top7, "load", lambda d, s: {"games": []})
    monkeypatch.setattr(run.schedule, "slots", lambda *a, **k: [slot])
    monkeypatch.setattr(run, "team_charts", lambda cfg, depth: None)
    calls = []

    def broken(s, data, season):
        calls.append(s["id"])
        raise RuntimeError("card.jpg: card overflows at every trim level")
    monkeypatch.setattr(run, "build_card", broken)
    args = lambda now, card=None: argparse.Namespace(  # noqa: E731
        data=str(tmp_path), season=None, now=now, card=card, plan=False, retry_failed=False)
    # First run in the window: fails and logs the card.
    assert run.cmd_build(args("2026-12-12T22:00:00+00:00")) == 1
    log = run._json(run.FAILED, {})
    assert log["team-rb-2026-12-12-WAS"]["error"].startswith("RuntimeError: card.jpg")
    # Fifteen minutes later, still inside the 12-hour window: skipped, run passes.
    assert run.cmd_build(args("2026-12-12T22:15:00+00:00")) == 0
    assert calls == ["team-rb-2026-12-12-WAS"]
    # A manual run by card ID still tries it, and a success clears the log.
    monkeypatch.setattr(run, "build_card", lambda s, d, y: {"id": s["id"]})
    monkeypatch.setattr(run, "write_outbox", lambda card, mode: social / "outbox" / card["id"])
    monkeypatch.setattr(run, "config", lambda: {"mode": {"team": "dry-run"}})
    assert run.cmd_build(args("2026-12-13T12:00:00+00:00", card="team-rb-2026-12-12-WAS")) == 0
    assert not run.FAILED.exists()


def _fake_build(tmp_path, monkeypatch, slots, failed=None):
    """social/run.py with its files in tmp_path, the given slots, and no real data or rendering."""
    import json as _j
    run = _social_run()
    social = tmp_path / "social"
    social.mkdir(exist_ok=True)
    for name, path in [("FAILED", "failed.json"), ("POSTED", "posted.json"), ("PENDING", "pending.json")]:
        monkeypatch.setattr(run, name, social / path)
    monkeypatch.setattr(run, "OUTBOX", social / "outbox")
    monkeypatch.setattr(run, "ROOT", tmp_path)
    if failed:
        (social / "failed.json").write_text(_j.dumps(failed))
    (tmp_path / "meta.json").write_text('{"season": 2026}')
    monkeypatch.setattr(run, "config", lambda: {"mode": {"team": "dry-run"}})
    monkeypatch.setattr(run.top7, "load", lambda d, s: {"games": []})
    monkeypatch.setattr(run.schedule, "slots", lambda *a, **k: slots)
    monkeypatch.setattr(run, "team_charts", lambda cfg, depth: None)
    built = []
    monkeypatch.setattr(run, "build_card", lambda s, d, y: built.append(s["id"]) or {"id": s["id"]})
    monkeypatch.setattr(run, "write_outbox", lambda card, mode: social / "outbox" / card["id"])
    return run, built


def _ns(tmp_path, **kw):
    import argparse
    base = dict(data=str(tmp_path), season=None, now="2026-12-14T20:00:00+00:00", card=None, plan=False,
                retry_failed=False)
    return argparse.Namespace(**{**base, **kw})


def test_unknown_card_id_fails_loudly(tmp_path, monkeypatch, capsys):
    slot = {"id": "team-rb-2026-12-12-WAS", "type": "team", "due": datetime(2026, 12, 12, 17, tzinfo=ET)}
    run, built = _fake_build(tmp_path, monkeypatch, [slot])
    # One letter off ("WSH" for "WAS"): used to build nothing and pass.
    assert run.cmd_build(_ns(tmp_path, card="team-rb-2026-12-12-WSH")) == 1
    assert built == [] and "::error title=No card named team-rb-2026-12-12-WSH" in capsys.readouterr().out
    assert run.cmd_build(_ns(tmp_path, plan=True, card="team-rb-2026-12-12-WSH")) == 1  # plan step too
    assert run.cmd_build(_ns(tmp_path, card="team-rb-2026-12-12-WAS")) == 0 and built == ["team-rb-2026-12-12-WAS"]


def test_retry_failed_skips_closed_issues_and_clears_built(tmp_path, monkeypatch):
    due = datetime(2026, 12, 12, 17, tzinfo=ET)
    slots = [{"id": f"team-{p}-2026-12-12-WAS", "type": "team", "due": due} for p in ("rb", "wr", "te")]
    failed = {"team-rb-2026-12-12-WAS": {"error": "RuntimeError: x", "issue": 7},
              "team-wr-2026-12-12-WAS": {"error": "RuntimeError: y", "issue": 8}}
    run, built = _fake_build(tmp_path, monkeypatch, slots, failed)
    closed = []
    monkeypatch.setattr(run.alerts, "is_open", lambda n: n != 8)  # owner closed #8 to drop that card
    monkeypatch.setattr(run.alerts, "resolved", lambda cid, n: closed.append((cid, n)))
    # RB is retried (issue open), WR skipped (closed), TE never failed. Well past the 12-hour window.
    assert run.cmd_build(_ns(tmp_path, retry_failed=True)) == 0
    assert built == ["team-rb-2026-12-12-WAS"] and closed == [("team-rb-2026-12-12-WAS", 7)]
    assert set(run._json(run.FAILED, {})) == {"team-wr-2026-12-12-WAS"}


def test_failure_steps_text():
    import alerts
    due = datetime(2026, 12, 12, 17, tzinfo=ET)
    assert alerts.when(due) == "Sat Dec 12, 5:00 PM ET"
    assert alerts.when(datetime(2026, 12, 13, 9, tzinfo=ET)) == "Sun Dec 13, 9:00 AM ET"
    body = alerts.steps("team-rb-2026-12-12-WAS", "RuntimeError: card.jpg: card overflows at every trim level",
                        due, "https://github.com/sos-fantasy/stars-of-sabotage/actions/runs/1", "sos-fantasy")
    assert body.startswith("@sos-fantasy the social card `team-rb-2026-12-12-WAS` crashed")
    for must in ("Scheduled for: Sat Dec 12, 5:00 PM ET", "actions/runs/1", "actions/workflows/social-schedule.yml",
                 "tick **Retry failed cards**", "Leave the branch on `main`", "## To drop it", "Close this issue"):
        assert must in body, must
    assert [ln[:2] for ln in body.splitlines() if ln[:1].isdigit()] == ["1.", "2.", "3.", "4."]
    assert "\u2014" not in body


def test_failure_alert_outside_actions(tmp_path, monkeypatch, capsys):
    import alerts
    for k in ("GH_TOKEN", "GITHUB_REPOSITORY"):
        monkeypatch.delenv(k, raising=False)
    monkeypatch.setenv("GITHUB_STEP_SUMMARY", str(tmp_path / "summary.md"))
    monkeypatch.setattr(alerts.subprocess, "run", lambda *a, **k: pytest.fail("gh called outside Actions"))
    alerts.annotate("team-rb-2026-12-12-WAS", "RuntimeError: 100% over\nline two")
    out = capsys.readouterr().out
    assert out.startswith("::error title=Card failed: team-rb-2026-12-12-WAS::RuntimeError: 100%25 over line two.")
    entry = alerts.report("team-rb-2026-12-12-WAS", {"error": "RuntimeError: x"}, None)
    assert "issue" not in entry
    assert (tmp_path / "summary.md").read_text().startswith("## Card failed: `team-rb-2026-12-12-WAS`")
    assert alerts.is_open(5) is True


def test_publish_wait_is_one_budget_for_the_whole_run(tmp_path, monkeypatch):
    # Dec 20, 2026: two cards each waited the full 20 minutes for Hostinger and the job hit its
    # 40-minute limit. With one shared budget, a 600 s wait and 30 s rounds the run checks the
    # first card at t = 0, 30, ..., 570 (20 checks) and gives up at 600 s; the second card gets
    # no further wait, so the run ends after 600 s instead of 1200 s.
    import importlib.util, json as _j, types
    spec = importlib.util.spec_from_file_location(
        "social_run3", Path(__file__).resolve().parents[1] / "pipeline" / "social" / "run.py")
    run = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(run)
    pending, posted = tmp_path / "pending.json", tmp_path / "posted.json"
    pending.write_text('["a-1", "b-2"]')
    monkeypatch.setattr(run, "PENDING", pending)
    monkeypatch.setattr(run, "POSTED", posted)
    monkeypatch.setattr(run, "config", lambda: {"platforms": ["instagram", "facebook"]})
    clock = {"t": 0.0}
    monkeypatch.setattr(run.time, "time", lambda: clock["t"])
    monkeypatch.setattr(run.time, "sleep", lambda s: clock.__setitem__("t", clock["t"] + s))
    checks = []
    monkeypatch.setattr(run, "_live", lambda url: checks.append(url) or False)
    def boom(*a):
        pytest.fail("posted without a live image")
    monkeypatch.setitem(sys.modules, "meta", types.SimpleNamespace(publish_instagram=boom, publish_facebook=boom))
    assert run.cmd_publish(types.SimpleNamespace(wait=600)) == 0
    assert clock["t"] == 600
    assert len(checks) == 20 and all(u.endswith("a-1.jpg") for u in checks)
    assert _j.loads(pending.read_text()) == ["a-1", "b-2"]  # both stay queued for the next run


def test_instagram_media_timeout_is_retried(monkeypatch):
    # Dec 28, 2026: Instagram answered {"code": -2, "error_subcode": 2207003, "message": "Timeout"}
    # while fetching a just-hosted image. One failure, then success: 2 calls, one 60 s pause.
    import importlib.util
    spec = importlib.util.spec_from_file_location(
        "social_run4", Path(__file__).resolve().parents[1] / "pipeline" / "social" / "run.py")
    run = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(run)
    pauses, calls = [], []
    monkeypatch.setattr(run.time, "sleep", pauses.append)
    def slow():
        calls.append(1)
        if len(calls) == 1:
            raise SystemExit('HTTP 400 {"error": {"message": "Timeout", "code": -2, "error_subcode": 2207003}}')
        return {"id": "3"}
    assert run._retry_fetch(slow, "t") == {"id": "3"}
    assert len(calls) == 2 and pauses == [60]
