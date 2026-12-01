"""When each social card is due, in Eastern time.

Game cards: every game that is not a Sunday afternoon game (Thursday, Saturday,
Sunday night, Monday, holidays) posts the next morning at 9 AM ET. A Sunday
night game posts Monday at 1 PM, because Monday 9 AM belongs to Sunday Wreckage.
Two games due in the same slot are spaced an hour apart in kickoff order.

Sunday Wreckage: Monday 9 AM ET after that week's Sunday afternoon games.

Team charts (nightly): 5 PM running backs, 7 PM wide receivers, 9 PM tight ends, one team a
night in nickname order from the start date, every day from the start date through the day
after the last scheduled game.

Super Star: Saturday 9 AM, one record a week (1080 x 1080).

Comparison: Sunday 9 AM, after the week went final.

Leaderboards: Tuesday noon and Saturday 1 PM, one category each, rotating.

The Dream Wreck: Wednesday noon, two days after the week's last game.

Award cards: Tuesday 1 PM (Saboteur), Wednesday 9 AM (Best Non-QB) and 1 PM (Butterfingers),
Thursday 9 AM (Kicker) and 1 PM (Defense), counted from the day after the week's last game.

A card stays due for WINDOW after its slot so a late data refresh or a missed
hourly run still posts it the same day.
"""
from __future__ import annotations

from datetime import date, datetime, time, timedelta
from zoneinfo import ZoneInfo

from top7 import is_night, is_sunday_afternoon, weekday

ET = ZoneInfo("America/New_York")
WINDOW = timedelta(hours=12)


def _at(d: date, hour: int) -> datetime:
    return datetime.combine(d, time(hour, 0), tzinfo=ET)


def slots(games: list[dict], season: int, teams: dict | None = None, awards_on: bool = False,
          dream_on: bool = False, leaders_on: bool = False,
          compare_on: bool = False, superstar_on: bool = False) -> list[dict]:
    out, taken = [], {}
    standalone = sorted((g for g in games if not is_sunday_afternoon(g)),
                        key=lambda g: (g["gameday"], g.get("gametime") or ""))
    for g in standalone:
        day = date.fromisoformat(g["gameday"]) + timedelta(days=1)
        hour = 13 if weekday(g) == "SUNDAY" and is_night(g) else 9
        key = (day, hour)
        while key in taken:  # same slot already used: next hour
            key = (key[0], key[1] + 1)
        taken[key] = g["game_id"]
        out.append({"id": f"game-{g['game_id']}", "type": "game", "game_id": g["game_id"],
                    "week": g["week"], "due": _at(*key)})
    sundays = {}
    for g in games:
        if is_sunday_afternoon(g):
            sundays.setdefault(g["week"], g["gameday"])
    for week, sunday in sundays.items():
        out.append({"id": f"wreckage-{season}-{week:02d}", "type": "wreckage", "week": week,
                    "due": _at(date.fromisoformat(sunday) + timedelta(days=1), 9)})
    if superstar_on:
        from superstar import slots as superstar_slots
        out += superstar_slots(games, season)
    if compare_on:
        from compare import slots as compare_slots
        out += compare_slots(games, season)
    if leaders_on:
        from leaders import slots as leader_slots
        out += leader_slots(games, season)
    if dream_on:
        from dream import slot as dream_slots
        out += dream_slots(games, season)
    if awards_on:
        from awards import slots as award_slots
        out += award_slots(games, season)
    if teams and games:
        from team_chart import KINDS, team_for
        last = max(date.fromisoformat(g["gameday"]) for g in games) + timedelta(days=1)
        day = teams["start"]
        while day <= last:
            team = team_for(day, teams["start"], teams["order"])
            for pos, (hour, *_rest) in KINDS.items():
                out.append({"id": f"team-{pos.lower()}-{day.isoformat()}-{team}", "type": "team", "team": team,
                            "pos": pos, "day": day, "week": None, "due": _at(day, hour)})
            day += timedelta(days=1)
    return sorted(out, key=lambda s: s["due"])


def due(all_slots: list[dict], now: datetime, done: set[str]) -> list[dict]:
    return [s for s in all_slots if s["due"] <= now < s["due"] + WINDOW and s["id"] not in done]
