"""Stable Parquet schemas. Missing source statistics stay null, not zero."""
import json

import pyarrow as pa

BATTING_FIELDS = {
    "gamesPlayed": "G", "plateAppearances": "batting_PA", "atBats": "batting_AB",
    "runs": "batting_R", "hits": "batting_H", "doubles": "batting_2B",
    "triples": "batting_3B", "homeRuns": "batting_HR", "rbi": "batting_RBI",
    "baseOnBalls": "batting_BB", "intentionalWalks": "batting_IBB",
    "strikeOuts": "batting_SO", "hitByPitch": "batting_HBP",
    "stolenBases": "batting_SB", "caughtStealing": "batting_CS",
    "totalBases": "batting_TB", "sacBunts": "batting_SH", "sacFlies": "batting_SF",
    "groundIntoDoublePlay": "batting_GiDP", "leftOnBase": "batting_LOB",
    "groundOuts": "batting_GO", "airOuts": "batting_AO",
    "numberOfPitches": "batting_pitches_faced",
}
PITCHING_FIELDS = {
    "gamesPitched": "pitching_G", "gamesStarted": "pitching_GS",
    "inningsPitched": "pitching_IP_str", "outs": "pitching_outs",
    "hits": "pitching_H", "runs": "pitching_R", "earnedRuns": "pitching_ER",
    "homeRuns": "pitching_HR", "baseOnBalls": "pitching_BB",
    "intentionalWalks": "pitching_IBB", "strikeOuts": "pitching_SO",
    "hitByPitch": "pitching_HBP", "battersFaced": "pitching_BF",
    "atBats": "pitching_AB", "numberOfPitches": "pitching_PI", "strikes": "pitching_PI_strikes",
    "wins": "pitching_W", "losses": "pitching_L", "saves": "pitching_SV",
    "holds": "pitching_HLD", "blownSaves": "pitching_BS",
    "wildPitches": "pitching_WP", "balks": "pitching_BK",
    "inheritedRunners": "pitching_IR", "inheritedRunnersScored": "pitching_IRS",
}
FIELDING_FIELDS = {
    "gamesStarted": "fielding_GS", "assists": "fielding_A", "putOuts": "fielding_PO", "errors": "fielding_E",
    "chances": "fielding_TC", "passedBall": "fielding_PB", "pickoffs": "fielding_PK",
    "stolenBases": "fielding_SB", "caughtStealing": "fielding_CS",  # steals against a catcher, thrown out or not
}
FIELD_MAPS = {"batting": BATTING_FIELDS, "pitching": PITCHING_FIELDS, "fielding": FIELDING_FIELDS}
# Where a hitter batted in the lineup (100 = leadoff starter, 101 = first substitute for that spot) and every
# position he played in the game, in order.
BATTING_EXTRAS = [("lineup_order", pa.int64()), ("positions_played", pa.string())]
COMMON = [
    ("season", pa.int64()), ("league_id", pa.int64()), ("league_name", pa.string()),
    ("sport_id", pa.int64()), ("team_level", pa.string()),
    ("team_id", pa.int64()), ("team_name", pa.string()),
    ("opponent_id", pa.int64()), ("opponent_name", pa.string()),
    ("player_id", pa.int64()), ("player_full_name", pa.string()),
    ("player_position", pa.string()), ("game_pk", pa.int64()),
    ("game_date", pa.string()), ("game_datetime", pa.string()),
    ("resume_date", pa.string()), ("game_number", pa.int64()),
    ("game_type", pa.string()), ("is_home", pa.bool_()),
    ("team_score", pa.int64()), ("opponent_score", pa.int64()),
    ("result", pa.string()), ("source_url", pa.string()),
    ("fetched_at", pa.string()), ("raw_stats_json", pa.string()),
]


_I, _F, _S, _B = pa.int64(), pa.float64(), pa.string(), pa.bool_()
# One row per pitch. Tracking fields (speed, location, spin, break, release, batted ball) are null where the
# park has no tracking: the whole of Double-A and High-A, Triple-A before 2023, and part of Single-A.
PITCH_COLUMNS = [
    ("season", _I), ("league_id", _I), ("sport_id", _I), ("team_level", _S), ("game_pk", _I),
    ("game_date", _S), ("game_type", _S), ("at_bat_index", _I), ("event_index", _I), ("pitch_number", _I),
    ("play_id", _S), ("inning", _I), ("is_top", _B),
    ("pitcher_id", _I), ("pitcher_name", _S), ("pitcher_hand", _S), ("pitcher_team_id", _I), ("pitcher_team_name", _S),
    ("batter_id", _I), ("batter_name", _S), ("bat_side", _S), ("batter_team_id", _I), ("batter_team_name", _S),
    ("balls", _I), ("strikes", _I), ("outs", _I),
    ("men_on", _S), ("home_score", _I), ("away_score", _I),  # base state, and the score when the at-bat began
    ("pitch_type_code", _S), ("pitch_type", _S), ("call_code", _S), ("call", _S),
    ("is_strike", _B), ("is_ball", _B), ("is_in_play", _B), ("is_swing", _B), ("is_whiff", _B),
    ("start_speed", _F), ("end_speed", _F), ("zone", _I), ("plate_x", _F), ("plate_z", _F),
    ("sz_top", _F), ("sz_bottom", _F), ("pfx_x", _F), ("pfx_z", _F),
    ("release_x", _F), ("release_y", _F), ("release_z", _F), ("extension", _F), ("plate_time", _F),
    ("spin_rate", _F), ("spin_direction", _F), ("break_angle", _F), ("break_length", _F),
    ("break_vertical", _F), ("break_vertical_induced", _F), ("break_horizontal", _F), ("type_confidence", _F),
    ("ax", _F), ("ay", _F), ("az", _F), ("vx0", _F), ("vy0", _F), ("vz0", _F), ("pitch_px", _F), ("pitch_py", _F),
    ("launch_speed", _F), ("launch_angle", _F), ("total_distance", _F), ("trajectory", _S), ("hardness", _S),
    ("hit_location", _S), ("hit_x", _F), ("hit_y", _F),
    ("pa_end", _B), ("pa_event", _S), ("pa_event_type", _S), ("pa_rbi", _I), ("fetched_at", _S),
]


def schema_for(kind):
    if kind == "pitches":
        return pa.schema(PITCH_COLUMNS)
    return pa.schema(COMMON + [
        (name, pa.string() if name == "pitching_IP_str" else pa.int64())
        for name in FIELD_MAPS[kind].values()
    ] + (BATTING_EXTRAS if kind == "batting" else []))


def stats_columns(kind, stats):
    row = {column: stats.get(key) for key, column in FIELD_MAPS[kind].items()}
    if kind == "pitching" and row["pitching_outs"] is None and stats.get("inningsPitched") is not None:
        whole, _, partial = str(stats["inningsPitched"]).partition(".")
        if partial not in ("", "0", "1", "2"):
            raise ValueError(f"Invalid baseball innings: {stats['inningsPitched']}")
        row["pitching_outs"] = int(whole) * 3 + int(partial or 0)
    row["raw_stats_json"] = json.dumps(stats, sort_keys=True, separators=(",", ":"))
    return row
