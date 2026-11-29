"""Pitch-by-pitch rows from the live game feed: one row per pitch, with tracking and batted-ball data."""
from datetime import date

from .config import LEVELS

# `details.call.description` wording: any swing, and the swings that missed.
SWING_WORDS = ("Swinging", "Foul", "Missed Bunt")
WHIFF_WORDS = ("Swinging", "Foul Tip", "Missed Bunt")


def pitch_path(season, league_id, game_date):
    """One file per league and month keeps each checkpoint rewriting a few files, not one per team."""
    return f"pitches/season-{int(season)}/league-{int(league_id)}/{date.fromisoformat(game_date):%Y-%m}.parquet"


def _number(value):
    return float(value) if isinstance(value, (int, float)) and not isinstance(value, bool) else None


def _whole(value):
    number = _number(value)
    return int(number) if number is not None else None


def _count(after, balls, strikes):
    """The balls and strikes an event reports, or the ones before it when it reports none."""
    return (after["balls"] if after.get("balls") is not None else balls,
            after["strikes"] if after.get("strikes") is not None else strikes)


def parse_pitches(game, feed, fetched_at):
    """{table path: pitch rows} for one game; empty when the feed lists no plays. A malformed feed is a ValueError."""
    try:
        return _parse(game, feed, fetched_at)
    except (KeyError, TypeError, AttributeError) as exc:
        raise ValueError(f"Game {game.get('gamePk')}: malformed play-by-play ({exc!r})") from exc


def _parse(game, feed, fetched_at):
    pk, season = int(game["gamePk"]), int(game["season"])
    if int(feed.get("gamePk") or 0) != pk:
        raise ValueError(f"Game {pk}: play-by-play feed belongs to another game")
    plays = (feed.get("liveData") or {}).get("plays", {}).get("allPlays") or []
    teams = {side: game["teams"][side]["team"] for side in ("home", "away")}
    league = teams["home"].get("league") or {}
    sport_id = int(teams["home"].get("sport", {}).get("id", game["sport_id"]))
    if sport_id not in LEVELS or not league.get("id"):
        raise ValueError(f"Game {pk}: missing or unsupported league/level metadata")
    base = {"season": season, "league_id": int(league["id"]), "sport_id": sport_id, "team_level": LEVELS[sport_id],
            "game_pk": pk, "game_date": game["officialDate"], "game_type": game["gameType"], "fetched_at": fetched_at}
    rows, score = [], {"home": 0, "away": 0}  # the score when each at-bat began: a play's own score is the one after it
    for play in plays:
        about, matchup, result = play.get("about", {}), play.get("matchup", {}), play.get("result", {})
        pitcher, batter = matchup.get("pitcher", {}), matchup.get("batter", {})
        all_events = play.get("playEvents", [])
        pitches = [e for e in all_events if e.get("isPitch")]
        before = dict(score)
        score = {side: result.get(f"{side}Score", score[side]) for side in score}
        if not pitches:
            continue
        if not pitcher.get("id") or not batter.get("id") or about.get("atBatIndex") is None:
            raise ValueError(f"Game {pk}: pitch without its pitcher, batter or at-bat number")
        top = about.get("halfInning") == "top"
        fielding, batting = (teams["home"], teams["away"]) if top else (teams["away"], teams["home"])
        # The count the plate appearance reached, counting a pitch-clock ball or strike that is not a pitch.
        final_balls, final_strikes = _count(next((e["count"] for e in reversed(all_events) if e.get("count")), {}), 0, 0)
        balls = strikes = 0  # the count before each pitch: an event's own count is the one after it
        for event in all_events:
            after = event.get("count") or {}
            if not event.get("isPitch"):
                balls, strikes = _count(after, balls, strikes)
                continue
            details, data = event.get("details") or {}, event.get("pitchData") or {}
            spot, breaks, hit = data.get("coordinates") or {}, data.get("breaks") or {}, event.get("hitData") or {}
            hit_spot, call = hit.get("coordinates") or {}, details.get("call") or {}
            kind = details.get("type") or {}
            words = call.get("description") or details.get("description") or ""
            in_play = bool(details.get("isInPlay"))
            ends = event is pitches[-1] and (in_play or final_balls >= 4 or final_strikes >= 3 or "Hit By Pitch" in words
                                             or result.get("eventType") == "catcher_interf")
            rows.append(dict(
                base, at_bat_index=int(about["atBatIndex"]), event_index=int(event["index"]),
                pitch_number=_whole(event.get("pitchNumber")), play_id=event.get("playId"),
                inning=_whole(about.get("inning")), is_top=top,
                pitcher_id=int(pitcher["id"]), pitcher_name=pitcher.get("fullName"),
                pitcher_hand=(matchup.get("pitchHand") or {}).get("code"),
                pitcher_team_id=int(fielding["id"]), pitcher_team_name=fielding.get("name"),
                batter_id=int(batter["id"]), batter_name=batter.get("fullName"),
                bat_side=(matchup.get("batSide") or {}).get("code"),
                batter_team_id=int(batting["id"]), batter_team_name=batting.get("name"),
                balls=balls, strikes=strikes, outs=_whole(after.get("outs")),
                men_on=(matchup.get("splits") or {}).get("menOnBase"),
                home_score=_whole(before["home"]), away_score=_whole(before["away"]),
                pitch_type_code=kind.get("code"), pitch_type=kind.get("description"),
                call_code=call.get("code") or details.get("code"), call=words or None,
                is_strike=details.get("isStrike"), is_ball=details.get("isBall"), is_in_play=in_play,
                is_swing=in_play or any(w in words for w in SWING_WORDS),
                is_whiff=any(w in words for w in WHIFF_WORDS),
                start_speed=_number(data.get("startSpeed")), end_speed=_number(data.get("endSpeed")),
                zone=_whole(data.get("zone")), plate_x=_number(spot.get("pX")), plate_z=_number(spot.get("pZ")),
                sz_top=_number(data.get("strikeZoneTop")), sz_bottom=_number(data.get("strikeZoneBottom")),
                pfx_x=_number(spot.get("pfxX")), pfx_z=_number(spot.get("pfxZ")),
                release_x=_number(spot.get("x0")), release_y=_number(spot.get("y0")), release_z=_number(spot.get("z0")),
                extension=_number(data.get("extension")), plate_time=_number(data.get("plateTime")),
                spin_rate=_number(breaks.get("spinRate")), spin_direction=_number(breaks.get("spinDirection")),
                break_angle=_number(breaks.get("breakAngle")), break_length=_number(breaks.get("breakLength")),
                break_vertical=_number(breaks.get("breakVertical")),
                break_vertical_induced=_number(breaks.get("breakVerticalInduced")),
                break_horizontal=_number(breaks.get("breakHorizontal")),
                type_confidence=_number(data.get("typeConfidence")),
                ax=_number(spot.get("aX")), ay=_number(spot.get("aY")), az=_number(spot.get("aZ")),
                vx0=_number(spot.get("vX0")), vy0=_number(spot.get("vY0")), vz0=_number(spot.get("vZ0")),
                pitch_px=_number(spot.get("x")), pitch_py=_number(spot.get("y")),
                launch_speed=_number(hit.get("launchSpeed")), launch_angle=_number(hit.get("launchAngle")),
                total_distance=_number(hit.get("totalDistance")), trajectory=hit.get("trajectory"),
                hardness=hit.get("hardness"), hit_location=hit.get("location"),
                hit_x=_number(hit_spot.get("coordX")), hit_y=_number(hit_spot.get("coordY")),
                pa_end=ends, pa_event=result.get("event") if ends else None,
                pa_event_type=result.get("eventType") if ends else None,
                pa_rbi=_whole(result.get("rbi")) if ends else None))
            balls, strikes = _count(after, balls, strikes)
    return {pitch_path(season, league["id"], game["officialDate"]): rows} if rows else {}
