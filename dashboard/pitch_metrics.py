"""Pitch-by-pitch measures and scouting grades.

Like `metrics.py`, counts are added first and rates taken last, so the same formulas serve one game, one
player or a whole league. A measure stays unknown (NaN) where the park has no tracking or the sample is too small.
"""
from statistics import NormalDist

import numpy as np
import pandas as pd

from dashboard.metrics import divide, percentile_rank

FAMILY = {"FF": "Fastball", "FA": "Fastball", "FT": "Fastball", "SI": "Fastball", "FC": "Fastball",
          "SL": "Breaking", "ST": "Breaking", "SV": "Breaking", "CU": "Breaking", "KC": "Breaking", "CS": "Breaking", "GY": "Breaking",
          "CH": "Offspeed", "FS": "Offspeed", "FO": "Offspeed", "SC": "Offspeed", "KN": "Offspeed", "EP": "Offspeed"}
HARD_HIT_MPH = 95
SWEET_SPOT = (8, 32)  # launch angle in degrees
SPRAY_CENTER = 15  # degrees either side of straightaway that still count as up the middle
# Plate coordinates, in feet, as the catcher sees them: x is 0 at the middle of the plate.
PLATE_HALF_WIDTH = 17 / 12 / 2
NO_WALK_AB = ("walk", "intent_walk", "hit_by_pitch", "sac_fly", "sac_bunt", "sac_fly_double_play", "sac_bunt_double_play",
              "catcher_interf")
HIT_BASES = {"single": 1, "double": 2, "triple": 3, "home_run": 4}

# What `additive` reads from a pitch file; league-wide work loads nothing more.
READ_COLUMNS = ["game_pk", "pitcher_id", "batter_id", "bat_side", "pitch_type_code", "call", "start_speed", "spin_rate", "extension",
                "pfx_x", "break_vertical_induced", "zone", "is_swing", "is_whiff", "launch_speed", "launch_angle", "trajectory", "hit_x", "hit_y",
                "pa_end", "pa_event_type", "is_strike", "is_ball", "is_in_play", "balls", "strikes", "plate_x", "plate_z", "sz_top", "sz_bottom",
                "release_y", "vx0", "vy0", "vz0", "ax", "ay", "az"]
# Every column the pitch lab reads; a file from an older scanner may lack some, which then read as empty.
LAB_COLUMNS = [*READ_COLUMNS, "game_date", "at_bat_index", "event_index", "pitch_type", "spin_direction", "release_x", "release_z", "pfx_z", "pa_event",
               "pitcher_hand", "pitcher_name", "batter_name", "inning", "is_top", "outs", "hit_location", "men_on", "home_score", "away_score", "release_y"]
REGIONS = ["heart", "shadow", "chase", "waste"]  # attack zones, by how far a pitch is from the middle of the strike zone
REGION_EDGES = [-np.inf, .67, 1.2, 1.8, np.inf]  # in units where the zone's edge is 1
MAX_COLUMNS = ["speed_max", "ev_max"]
BOX_SCORE_KEYS = ["AVG", "OBP", "SLG", "OPS", "PA"]  # the box score has its own versions of these: its numbers win


def spray_angle(x, y):
    """Direction of a batted ball in degrees: 0 straightaway, negative toward left field, positive toward right."""
    return np.degrees(np.arctan2(x - 125.42, 198.27 - y))


def approach_angle(df):
    """Vertical approach angle in degrees as the ball crosses the front of the plate: steeper (more negative) plays up in the zone.

    Solved from the release position, velocity and acceleration the feed gives, 17 inches from home plate's tip.
    """
    number = lambda column: pd.to_numeric(df[column], errors="coerce")
    y0, vy0, vz0, ay, az = number("release_y").fillna(50), number("vy0"), number("vz0"), number("ay"), number("az")
    with np.errstate(invalid="ignore", divide="ignore"):
        t = (-vy0 - np.sqrt(vy0 ** 2 - 2 * ay * (y0 - 17 / 12))) / ay
        return np.degrees(np.arctan2(vz0 + az * t, -(vy0 + ay * t)))


def attack_region(df):
    """heart, shadow, chase or waste for each tracked pitch (NaN where location is missing), judged against that batter's own zone."""
    number = lambda column: pd.to_numeric(df[column], errors="coerce")
    across = number("plate_x") / PLATE_HALF_WIDTH
    span = number("sz_top") - number("sz_bottom")
    height = (number("plate_z") - number("sz_bottom")) / span.where(span > 0)  # a flat or missing zone has no region
    reach = np.maximum(across.abs(), (height - .5).abs() / .5)
    return pd.cut(reach, REGION_EDGES, labels=REGIONS)


def additive(df, keys):
    """Counts and sums per group of `keys` (column names, `family` allowed): groups from different files can be added."""
    df = df.reindex(columns=sorted(set(df.columns) | set(READ_COLUMNS)))  # a file from an older scanner may lack a column
    df = df.assign(family=df["pitch_type_code"].map(FAMILY).fillna("Other"))
    number = lambda column: pd.to_numeric(df[column], errors="coerce")
    flag = lambda column: df[column].astype("boolean").fillna(False).astype(bool)
    swing, whiff = flag("is_swing"), flag("is_whiff")
    zone, speed, spin = number("zone"), number("start_speed"), number("spin_rate")
    move_x, move_z, reach = number("pfx_x"), number("break_vertical_induced"), number("extension")  # side movement, induced rise
    inside, outside = zone.between(1, 9), zone.between(11, 14)
    fastball = df["family"].eq("Fastball")
    exit_speed, angle = number("launch_speed"), number("launch_angle")
    side, direction = df["bat_side"], spray_angle(number("hit_x"), number("hit_y"))
    event, ends = df["pa_event_type"], flag("pa_end")
    bases = event.map(HIT_BASES)
    balls, strikes = number("balls"), number("strikes")
    first, two = balls.eq(0) & strikes.eq(0), strikes.eq(2)
    in_play = flag("is_in_play")
    low = np.where(exit_speed < 116, 26 - (exit_speed - 98), 8)  # the barrel zone widens about a degree a mph, to 8-50 degrees at 116
    high = np.where(exit_speed < 116, 30 + 20 / 18 * (exit_speed - 98), 50)
    barrel = (exit_speed >= 98) & (angle >= low) & (angle <= high)
    air = df["trajectory"].isin(["fly_ball", "line_drive"])
    pulled = ((side == "R") & (direction < -SPRAY_CENTER)) | ((side == "L") & (direction > SPRAY_CENTER))
    approach = approach_angle(df)
    region = attack_region(df)
    walked = event.isin(("walk", "intent_walk"))
    counts = pd.DataFrame({
        "pitches": 1, "swings": swing, "whiffs": whiff, "called": df["call"].eq("Called Strike"),
        "zone_n": inside, "zone_swings": inside & swing, "zone_whiffs": inside & whiff, "out_n": outside, "out_swings": outside & swing,
        "tracked": speed.notna(), "speed_sum": speed.fillna(0), "fast_n": speed.notna() & fastball, "fast_sum": speed.where(fastball, 0).fillna(0),
        "spin_n": spin.notna(), "spin_sum": spin.fillna(0),
        "move_n": move_x.notna() & move_z.notna(), "pfx_x_sum": move_x.fillna(0), "pfx_z_sum": move_z.fillna(0),
        "ext_n": reach.notna(), "ext_sum": reach.fillna(0),
        "ev_n": exit_speed.notna(), "ev_sum": exit_speed.fillna(0), "hard": exit_speed >= HARD_HIT_MPH,
        "la_n": angle.notna(), "sweet": angle.between(*SWEET_SPOT),
        "traj_n": df["trajectory"].notna(), "gb": df["trajectory"].eq("ground_ball"), "fb": df["trajectory"].eq("fly_ball"),
        "ld": df["trajectory"].eq("line_drive"), "pu": df["trajectory"].eq("popup"),
        "la_sum": angle.fillna(0), "barrel": barrel, "pull_air": pulled & air,
        "fp_n": first, "fp_strike": first & (flag("is_strike") | in_play), "two_n": two, "two_k": two & ends & event.isin(("strikeout", "strikeout_double_play")),
        "balls_n": flag("is_ball"), "foul": df["call"].fillna("").str.contains("Foul"),
        "vaa_n": approach.notna(), "vaa_sum": approach.fillna(0), "az_n": region.notna(),
        **{f"az_{r}": region.eq(r) for r in REGIONS}, **{f"azs_{r}": region.eq(r) & swing for r in REGIONS}, **{f"azw_{r}": region.eq(r) & whiff for r in REGIONS},
        "spray_n": direction.notna(), "pull": pulled,
        "oppo": ((side == "R") & (direction > SPRAY_CENTER)) | ((side == "L") & (direction < -SPRAY_CENTER)),
        "pa": ends, "ab": ends & ~event.isin(NO_WALK_AB), "h": ends & bases.notna(), "tb": bases.where(ends, 0).fillna(0),
        "bb": ends & walked, "hbp": ends & event.eq("hit_by_pitch"), "sf": ends & event.isin(("sac_fly", "sac_fly_double_play")),
        "speed_max": speed, "ev_max": exit_speed})
    groups = [df[key].fillna("") if df[key].dtype == object else df[key] for key in keys]
    grouped = counts.groupby(groups, sort=False)
    table = grouped.sum().drop(columns=MAX_COLUMNS).join(grouped[MAX_COLUMNS].max())
    table.index.names = keys
    return table


def combine(tables, level=None):
    """Add `additive` tables together; `level` keeps only those index levels (a player across games, say)."""
    tables = [t for t in tables if not t.empty]
    if not tables:
        return pd.DataFrame()
    levels = level if level is not None else list(range(tables[0].index.nlevels))
    joined = pd.concat(tables)
    return joined.groupby(level=levels, sort=False).agg({c: "max" if c in MAX_COLUMNS else "sum" for c in joined})


# A rate is unknown below this many events: a few swings or balls in play say nothing about a player.
FLOORS = {"Whiff": ("swings", 60), "Chase": ("out_n", 40), "ZContact": ("zone_swings", 40),
          "FBVelo": ("fast_n", 60), "EV": ("ev_n", 25), "HardHit": ("ev_n", 25), "SweetSpot": ("la_n", 25),
          "GB": ("traj_n", 25), "FB": ("traj_n", 25), "LD": ("traj_n", 25),
          "Pull": ("spray_n", 25), "Oppo": ("spray_n", 25), "Spin": ("spin_n", 60), "Ext": ("ext_n", 60),
          "Zone": ("tracked", 100), "ZSwing": ("zone_n", 60), "Contact": ("swings", 60), "Foul": ("swings", 60), "FPS": ("fp_n", 60), "PutAway": ("two_n", 60),
          "Barrel": ("ev_n", 25), "AvgLA": ("la_n", 25), "PU": ("traj_n", 25), "PullAir": ("spray_n", 25), "Center": ("spray_n", 25), "VAA": ("vaa_n", 60),
          "Heart": ("az_n", 100), "Shadow": ("az_n", 100), "ChaseZone": ("az_n", 100), "Waste": ("az_n", 100)}


def rates(t, floors=True):
    """Rates and averages from `additive` counts; with `floors`, each is NaN below its sample floor.

    Ranking and grading use the floors. A table that shows its own counts beside the rate (one game, one pitch
    type, one hand) turns them off: a rate over few events is then readable for what it is.
    """
    r = pd.DataFrame(index=t.index)
    r["Pitches"], r["Tracked"] = t["pitches"], t["tracked"]
    r["Swing"] = divide(t["swings"], t["pitches"])
    r["Whiff"] = divide(t["whiffs"], t["swings"])
    r["CSW"] = divide(t["called"] + t["whiffs"], t["pitches"])
    r["Chase"] = divide(t["out_swings"], t["out_n"])
    r["ZContact"] = divide(t["zone_swings"] - t["zone_whiffs"], t["zone_swings"])
    r["Velo"], r["MaxVelo"] = divide(t["speed_sum"], t["tracked"]), t["speed_max"]
    r["FBVelo"] = divide(t["fast_sum"], t["fast_n"])
    r["Spin"], r["Ext"] = divide(t["spin_sum"], t["spin_n"]), divide(t["ext_sum"], t["ext_n"])
    r["HBreak"], r["VBreak"] = divide(t["pfx_x_sum"], t["move_n"]), divide(t["pfx_z_sum"], t["move_n"])
    r["EV"], r["MaxEV"] = divide(t["ev_sum"], t["ev_n"]), t["ev_max"]
    r["HardHit"], r["SweetSpot"] = divide(t["hard"], t["ev_n"]), divide(t["sweet"], t["la_n"])
    for key, column in (("GB", "gb"), ("FB", "fb"), ("LD", "ld")):
        r[key] = divide(t[column], t["traj_n"])
    r["Pull"], r["Oppo"] = divide(t["pull"], t["spray_n"]), divide(t["oppo"], t["spray_n"])
    r["Zone"], r["ZSwing"] = divide(t["zone_n"], t["zone_n"] + t["out_n"]), divide(t["zone_swings"], t["zone_n"])
    r["Contact"], r["Foul"] = divide(t["swings"] - t["whiffs"], t["swings"]), divide(t["foul"], t["swings"])
    r["Ball"], r["Called"] = divide(t["balls_n"], t["pitches"]), divide(t["called"], t["pitches"])
    r["FPS"], r["PutAway"] = divide(t["fp_strike"], t["fp_n"]), divide(t["two_k"], t["two_n"])
    r["Barrel"], r["AvgLA"], r["PU"] = divide(t["barrel"], t["ev_n"]), divide(t["la_sum"], t["la_n"]), divide(t["pu"], t["traj_n"])
    r["PullAir"], r["Center"] = divide(t["pull_air"], t["spray_n"]), divide(t["spray_n"] - t["pull"] - t["oppo"], t["spray_n"])
    r["VAA"] = divide(t["vaa_sum"], t["vaa_n"])
    for region, name in zip(REGIONS, ("Heart", "Shadow", "ChaseZone", "Waste")):
        r[name] = divide(t[f"az_{region}"], t["az_n"])
    r["PA"], r["AVG"] = t["pa"], divide(t["h"], t["ab"])
    r["OBP"] = divide(t["h"] + t["bb"] + t["hbp"], t["ab"] + t["bb"] + t["hbp"] + t["sf"])
    r["SLG"] = divide(t["tb"], t["ab"])
    r["OPS"] = r["OBP"] + r["SLG"]
    if floors:
        for key, (column, floor) in FLOORS.items():
            r[key] = r[key].where(t[column] >= floor)
    return r


# 20-80 tool grades, each the average rank of a few measures. `lo` marks a measure where lower is better.
TOOLS = {
    "batting": {"Hit": [("K_pct", "lo"), ("AVG", "hi"), ("Whiff", "lo"), ("ZContact", "hi")],  # contact rate is 1 - whiff rate: counting both would double the same signal
                "Power": [("ISO", "hi"), ("EV", "hi"), ("HardHit", "hi"), ("SweetSpot", "hi"), ("Barrel", "hi")],
                "Discipline": [("BB_pct", "hi"), ("Chase", "lo")],
                "Speed": [("SB_PA", "hi"), ("3B_PA", "hi")]},
    "pitching": {"Stuff": [("FBVelo", "hi"), ("Whiff", "hi"), ("Spin", "hi")],
                 "Bat-missing": [("K_pct", "hi"), ("CSW", "hi"), ("Chase", "hi"), ("PutAway", "hi")],
                 "Command": [("BB_pct", "lo"), ("Strike_pct", "hi"), ("FPS", "hi")],
                 "Run prevention": [("HR9", "lo"), ("WHIP", "lo"), ("HardHit", "lo"), ("GB", "hi")]},
}
TRAIT_NAMES = {"K_pct": "Strikeouts", "BB_pct": "Walks", "AVG": "Batting average", "ISO": "Raw power",
               "Whiff": "Swing and miss", "ZContact": "Zone contact", "EV": "Exit speed", "HardHit": "Hard contact",
               "SweetSpot": "Sweet-spot angle", "Chase": "Chase rate", "SB_PA": "Steals per PA",
               "3B_PA": "Triples per PA", "FBVelo": "Fastball speed", "Spin": "Spin rate", "CSW": "Called + whiffs",
               "Contact": "Contact rate", "Barrel": "Barrel rate", "FPS": "First-pitch strikes", "PutAway": "Put-away rate",
               "Strike_pct": "Strikes thrown", "HR9": "Home runs allowed", "WHIP": "Baserunners", "GB": "Ground balls",
               "E_100": "Errors per 100", "TC_G": "Chances a game", "CS_pct": "Runners thrown out", "A_G": "Outfield assists"}
UNIT = {"K_pct": "{:.1%}", "BB_pct": "{:.1%}", "Whiff": "{:.1%}", "ZContact": "{:.1%}", "HardHit": "{:.1%}", "SweetSpot": "{:.1%}",
        "Chase": "{:.1%}", "CSW": "{:.1%}", "Strike_pct": "{:.1%}", "GB": "{:.1%}", "AVG": "{:.3f}", "ISO": "{:.3f}",
        "SB_PA": "{:.3f}", "3B_PA": "{:.3f}", "EV": "{:.1f} mph", "FBVelo": "{:.1f} mph", "Spin": "{:.0f} rpm",
        "HR9": "{:.2f} per 9", "WHIP": "{:.2f}", "E_100": "{:.1f}", "Contact": "{:.1%}", "Barrel": "{:.1%}", "FPS": "{:.1%}", "PutAway": "{:.1%}", "TC_G": "{:.1f}", "CS_pct": "{:.0%}", "A_G": "{:.2f}"}


def grade(percentile):
    """The 20-80 scouting scale: 50 is the level's average, each 10 points is one standard deviation, in steps of 5."""
    if pd.isna(percentile):
        return np.nan
    z = NormalDist().inv_cdf(min(max(percentile, .5), 99.5) / 100)
    return int(min(80, max(20, 5 * round((50 + 10 * z) / 5))))


def scout(own, peers, kind, strong=70, weak=30, tools=None):
    """Rank one player on every tool measure against his peers.

    `own` maps a measure to his value and `peers` has one row per peer. Returns (measures, grades): the measures
    table (tool, label, value text, rank 0-100 where 100 is best, peer count, side) and {tool: 20-80 grade or NaN}.
    `tools` replaces the batting or pitching tool list (fielding passes its own).
    """
    rows = []
    for tool, specs in (tools or TOOLS[kind]).items():
        for key, way in specs:
            value = own.get(key, np.nan)
            pool = peers[key] if key in peers else pd.Series(dtype=float)
            rank = percentile_rank(pool, value, way == "lo")
            side = "Strength" if rank >= strong else "Weakness" if rank <= weak else "Average" if pd.notna(rank) else None
            rows.append({"tool": tool, "key": key, "measure": TRAIT_NAMES[key], "value": UNIT[key].format(value) if pd.notna(value) else "N/A",
                         "rank": rank, "peers": int(pd.to_numeric(pool, errors="coerce").notna().sum()), "side": side})
    table = pd.DataFrame(rows, columns=["tool", "key", "measure", "value", "rank", "peers", "side"])
    grades = {tool: grade(part["rank"].mean()) for tool, part in table.groupby("tool", sort=False)}
    return table, grades


def risk_flags(line, kind, rate_row, pitch_rows):
    """Plain-language reasons to be careful with this player's numbers; an empty list means none stood out."""
    flags = []
    if kind == "batting":
        sample, babip = line.get("PA"), line.get("BABIP")
        if pd.notna(sample) and sample < 150:
            flags.append(f"Small sample: {int(sample)} plate appearances.")
        if pd.notna(babip) and pd.notna(sample) and sample >= 100 and not .250 <= babip <= .350:
            flags.append(f"Batting average on balls in play is {babip:.3f}: results may move back toward the norm ({'down' if babip > .3 else 'up'}).")
        if pd.notna(line.get("K_pct")) and line["K_pct"] >= .28:
            flags.append(f"Strikes out in {line['K_pct']:.0%} of plate appearances.")
    else:
        sample = line.get("IP")
        if pd.notna(sample) and sample < 30:
            flags.append(f"Small sample: {sample:.1f} innings.")
        if pd.notna(line.get("BB_pct")) and line["BB_pct"] >= .11:
            flags.append(f"Walks {line['BB_pct']:.0%} of batters faced.")
        if pd.notna(line.get("HR9")) and line["HR9"] >= 1.4:
            flags.append(f"Allows {line['HR9']:.1f} home runs per nine innings.")
        gap = line.get("ERA", np.nan) - line.get("FIP_est", np.nan)
        if pd.notna(gap) and abs(gap) >= 1:
            flags.append(f"ERA is {abs(gap):.1f} runs {'better' if gap < 0 else 'worse'} than FIP: run results may move back toward the peripherals.")
        drop = velocity_change(pitch_rows)
        if pd.notna(drop) and drop <= -1:
            flags.append(f"Fastball speed fell {abs(drop):.1f} mph from the first third of his outings to the last third: check workload or health.")
    if pd.isna(rate_row.get("Tracked")) or rate_row.get("Tracked", 0) == 0:
        flags.append("No pitch tracking here: grades rest on box-score results.")
    return flags


def velocity_change(pitches):
    """Average fastball speed in a pitcher's last third of games minus the first third (mph); NaN without enough data."""
    if pitches.empty:
        return np.nan
    fast = pitches[pitches["pitch_type_code"].map(FAMILY).eq("Fastball") & pitches["start_speed"].notna()]
    games = fast.groupby("game_pk")["game_date"].first().sort_values()
    if len(games) < 6:
        return np.nan
    third = len(games) // 3
    speed = fast.groupby("game_pk")["start_speed"].mean()
    return float(speed[games.index[-third:]].mean() - speed[games.index[:third]].mean())


def split_lines(pitches, key):
    """Plate-appearance results (AVG/OBP/SLG) and pitch rates for each value of `key` (the other side's hand, base state...)."""
    return rates(additive(pitches, [key]), floors=False) if not pitches.empty else pd.DataFrame()


def situations(pitches):
    """Results in the situations scouts read as competitiveness: runners in scoring position, and close games late."""
    if pitches.empty:
        return pd.DataFrame()
    margin = (pitches["home_score"] - pitches["away_score"]).abs()
    tags = {"RISP": ~pitches["men_on"].isin(["Empty", "Men_On"]) & pitches["men_on"].notna(),
            "Late, close": pitches["inning"].ge(7) & margin.le(2),
            "Bases empty": pitches["men_on"].eq("Empty")}
    rows = []
    for name, mask in tags.items():
        if mask.any():
            line = rates(additive(pitches[mask].assign(_all=1), ["_all"])).iloc[0]
            rows.append({"Situation": name, "PA": int(line["PA"]), "AVG": line["AVG"], "OBP": line["OBP"], "SLG": line["SLG"], "OPS": line["OPS"]})
    return pd.DataFrame(rows)


def with_speed(table):
    """Add the two speed proxies (steals and triples per plate appearance) to a batting table or line."""
    table["SB_PA"], table["3B_PA"] = divide(table["SB"], table["PA"]), divide(table["3B"], table["PA"])
    return table


STATES = ["0-0", "Pitcher ahead", "Even", "Hitter ahead", "Two strikes"]


def count_state(pitches):
    """Where the count stood before each pitch: 0-0, pitcher ahead (more strikes), even, hitter ahead (more balls), or two strikes."""
    balls, strikes = pd.to_numeric(pitches["balls"], errors="coerce"), pd.to_numeric(pitches["strikes"], errors="coerce")
    state = np.select([strikes.eq(2), balls.eq(0) & strikes.eq(0), strikes > balls, balls > strikes, balls.eq(strikes)],
                      ["Two strikes", "0-0", "Pitcher ahead", "Hitter ahead", "Even"], default="")
    return pd.Series(state, index=pitches.index).replace("", np.nan)


def state_table(pitches):
    """Pitch rates for each count state, in the order of STATES."""
    if pitches.empty:
        return pd.DataFrame()
    table = rates(additive(pitches.assign(state=count_state(pitches)).dropna(subset=["state"]), ["state"]), floors=False)
    return table.reindex([s for s in STATES if s in table.index])


def mix_by_state(pitches):
    """Share of each pitch type thrown in each count state (rows sum to 1); columns are pitch type names, most thrown first."""
    tracked = pitches[pitches["pitch_type"].notna()].assign(state=lambda d: count_state(d)).dropna(subset=["state"])
    if tracked.empty:
        return pd.DataFrame()
    counts = pd.crosstab(tracked["state"], tracked["pitch_type"])
    counts = counts[counts.sum().sort_values(ascending=False).index].reindex([s for s in STATES if s in counts.index])
    return counts.div(counts.sum(axis=1), axis=0)


def attack_table(pitches):
    """Share of pitches, swing rate and whiff rate in the heart, shadow, chase and waste zones (judged against each batter's own zone)."""
    if pitches.empty:
        return pd.DataFrame()
    t = additive(pitches.assign(_all=1), ["_all"]).iloc[0]
    rows = [{"Zone": name, "Pitches": int(t[f"az_{r}"]), "Share": divide(t[f"az_{r}"], t["az_n"]), "Swing": divide(t[f"azs_{r}"], t[f"az_{r}"]),
             "Whiff": divide(t[f"azw_{r}"], t[f"azs_{r}"])} for r, name in zip(REGIONS, ("Heart", "Shadow", "Chase", "Waste"))]
    return pd.DataFrame(rows).set_index("Zone")
