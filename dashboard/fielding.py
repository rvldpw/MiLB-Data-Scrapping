"""Field and Arm grades from the fielding table.

A fielder is ranked only against players at the same position, because chances, assists and steals mean different things
at each one. Field is errors and chances a game. Arm is runners thrown out for a catcher and assists for an outfielder:
those are the only arms a box score measures, so an infielder gets no Arm grade. Chances depend on the pitching staff in
front of him (ground-ball pitchers feed an infield), so Field is a stand-in for range, not a measurement of it.
"""
import numpy as np
import pandas as pd

from dashboard.metrics import divide
from dashboard.pitch_metrics import scout

# The fielding positions that get graded. Left and right field share a group; centre field has its own bar.
GROUP = {"C": "C", "1B": "1B", "2B": "2B", "3B": "3B", "SS": "SS", "LF": "Corner OF", "RF": "Corner OF", "CF": "CF"}
FIELD_TOOLS = {"Field": [("E_100", "lo"), ("TC_G", "hi")]}
ARM_TOOLS = {"C": {"Arm": [("CS_pct", "hi")]}, "CF": {"Arm": [("A_G", "hi")]}, "Corner OF": {"Arm": [("A_G", "hi")]}}
# A rate is unknown below this much work: (the count it is measured on, the least that counts).
FLOORS = {"E_100": ("TC", 40), "TC_G": ("G", 10), "CS_pct": ("attempts", 15), "A_G": ("G", 20)}
COUNTS = ["TC", "PO", "A", "E", "PB", "SB", "CS"]
NO_GRADE = {"Field": np.nan, "Arm": np.nan}


def _sums(rows, by):
    """Games and fielding counts for each value of `by` (a list of column names)."""
    table = pd.DataFrame({"G": 1, **{c: rows[f"fielding_{c}"].fillna(0) for c in COUNTS}})
    return table.groupby([rows[k] for k in by]).sum()


def lines(rows):
    """One row per player and position group, for rows at a graded position."""
    rows = rows.assign(group=rows["player_position"].map(GROUP)).dropna(subset=["group"])
    return _sums(rows, ["player_id", "group"]) if not rows.empty else pd.DataFrame(columns=["G", *COUNTS])


def rates(t):
    """Errors per 100 chances, chances a game, outfield assists a game and the share of runners thrown out; NaN below the floors."""
    t = t.assign(attempts=t["SB"] + t["CS"])
    r = pd.DataFrame(index=t.index)
    r["G"], r["TC"] = t["G"], t["TC"]
    r["E_100"], r["TC_G"], r["A_G"] = 100 * divide(t["E"], t["TC"]), divide(t["TC"], t["G"]), divide(t["A"], t["G"])
    r["CS_pct"] = divide(t["CS"], t["attempts"])
    for key, (column, floor) in FLOORS.items():
        r[key] = r[key].where(t[column] >= floor)
    return r


def positions(rows, pid):
    """One player's line at every position he fielded, most chances first; catchers also get steals, throw-outs and passed balls."""
    mine = rows[rows["player_id"].eq(pid) & rows["player_position"].notna()]
    if mine.empty:
        return pd.DataFrame()
    t = _sums(mine, ["player_position"]).sort_values("TC", ascending=False)
    t = t[t.index.isin(GROUP) | (t["TC"] > 0)]  # a designated hitter or pinch hitter fielded nothing
    out = pd.DataFrame({"Games": t["G"].astype(int), "Chances": t["TC"].astype(int), "Putouts": t["PO"].astype(int), "Assists": t["A"].astype(int),
                        "Errors": t["E"].astype(int), "Fld %": divide(t["TC"] - t["E"], t["TC"])})
    if "C" in t.index:
        catcher = t.loc[["C"]]
        for label, value in (("SB against", catcher["SB"]), ("Caught", catcher["CS"]), ("Passed balls", catcher["PB"])):
            out[label] = value.astype(int).reindex(out.index)
        out["Caught %"] = divide(catcher["CS"], catcher["SB"] + catcher["CS"]).reindex(out.index)
    return out.rename_axis("Pos")


def scout_fielder(rows, pid):
    """Rank one player at his main position (the one with most chances).

    `rows` are the fielding lines of everyone in view. Returns (measures, grades, notes, positions, group): the measures table
    in the same shape as `pitch_metrics.scout`, a {tool: grade} dict for Field and Arm, a {tool: reason} dict for any grade
    that is N/A, his line at each position, and the position group he was ranked in (None when he has no graded position).
    """
    table, empty = lines(rows), pd.DataFrame(columns=["tool", "key", "measure", "value", "rank", "peers", "side"])
    if pid not in table.index.get_level_values(0):
        return empty, dict(NO_GRADE), {"Field": "no fielding", "Arm": "no fielding"}, positions(rows, pid), None
    group = table.loc[pid]["TC"].idxmax()
    peers = rates(table).xs(group, level="group")
    own = peers.loc[pid]
    measures, grades = scout(own, peers, "batting", tools=FIELD_TOOLS)
    notes = {}
    if group in ARM_TOOLS:
        arm, arm_grades = scout(own, peers, "batting", tools=ARM_TOOLS[group])
        measures, grades = pd.concat([measures, arm], ignore_index=True), {**grades, **arm_grades}
    else:
        grades["Arm"], notes["Arm"] = np.nan, f"not graded at {group}"
    for tool in ("Field", "Arm"):
        if pd.isna(grades[tool]) and tool not in notes:
            notes[tool] = "not enough data"  # his own chances are under the floor, or too few peers pass it
    return measures, grades, notes, positions(rows, pid), group
