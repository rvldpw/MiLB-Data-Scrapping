"""The pitcher's pitch lab: summary tiles for one pitch type or all, then Summary, Release, Movement, Location, Velocity, Approach and Table views."""
from html import escape

import pandas as pd
import streamlit as st

from dashboard import pitch_charts as pc
from dashboard.labkit import chart, game_tables, ring_items
from dashboard.pitch_cards import SHORT, circular_mean, hero, release_angles, tilt_clock
from dashboard.pitch_metrics import additive, approach_angle, attack_table, mix_by_state, rates, state_table
from dashboard.ui import rings, section

MODES = {"Count": "Pitches", "Whiff %": "Swing-and-miss rate", "Exit mph": "Exit speed"}  # short button labels, full chart names


def shape_table(view):
    """One row per pitch type: speed, spin and tilt, break, approach angle, release point and release angles. Tracked pitches only."""
    tracked = view[view["start_speed"].notna()]
    if tracked.empty:
        return pd.DataFrame()
    vertical, horizontal = release_angles(tracked)
    d = tracked.assign(v_angle=vertical, h_angle=horizontal, vaa=approach_angle(tracked))
    rows = {}
    for name, part in d.groupby("pitch_type", sort=False):
        mean = lambda column: pd.to_numeric(part[column], errors="coerce").mean()
        rows[name] = {"Pitches": len(part), "Avg mph": mean("start_speed"), "Top mph": part["start_speed"].max(), "Spin rpm": mean("spin_rate"),
                      "Tilt": tilt_clock(circular_mean(part["spin_direction"])), "Rise in": mean("break_vertical_induced"), "Side in": mean("pfx_x"),
                      "VAA °": mean("vaa"), "Reach ft": mean("extension"), "Height ft": mean("release_z"), "Across ft": mean("release_x"),
                      "V angle °": mean("v_angle"), "H angle °": mean("h_angle")}
    if not rows:
        return pd.DataFrame()  # every tracked pitch lacks a type
    return pd.DataFrame(rows).T.sort_values("Pitches", ascending=False).rename_axis("Pitch")


def results_table(view):
    """One row per pitch type: usage and what batters did against it."""
    t = rates(additive(view, ["pitch_type"]), floors=False)
    t = t.drop(index="", errors="ignore").sort_values("Pitches", ascending=False)
    out = pd.DataFrame({"Pitches": t["Pitches"].astype(int), "Usage": t["Pitches"] / t["Pitches"].sum(), "Swing": t["Swing"], "Whiff": t["Whiff"], "Called+whiff": t["CSW"],
                        "Chase": t["Chase"], "Zone": t["Zone"], "Contact": t["Contact"], "Exit mph": t["EV"], "Hard hit": t["HardHit"], "Barrel": t["Barrel"],
                        "Ground ball": t["GB"]})
    return out.rename_axis("Pitch")


def zone_table(view):
    """One row per pitch type: where it goes (heart, shadow, chase, waste) as shares of its tracked pitches."""
    t = rates(additive(view, ["pitch_type"]), floors=False).drop(index="", errors="ignore").sort_values("Pitches", ascending=False)
    return pd.DataFrame({"Pitches": t["Pitches"].astype(int), "Heart": t["Heart"], "Shadow": t["Shadow"], "Chase": t["ChaseZone"], "Waste": t["Waste"]}).rename_axis("Pitch")


def _show(table, **config):
    percent = st.column_config.NumberColumn(format="percent")
    columns = {c: percent for c in table.columns if c in ("Usage", "Swing", "Whiff", "Called+whiff", "Chase", "Zone", "Contact", "Hard hit", "Barrel", "Ground ball",
                                                           "Heart", "Shadow", "Waste", "Share")}
    columns.update({c: st.column_config.NumberColumn(c, format="%.1f") for c in table.columns if c.endswith((" mph", " in", " ft", " °"))} | config)
    if "Spin rpm" in table:
        columns["Spin rpm"] = st.column_config.NumberColumn("Spin rpm", format="%.0f")
    st.dataframe(table, width="stretch", column_config=columns)


def render(pid, pdf, detail):
    section("Pitch lab", "Every pitch he threw in these games. Pick a pitch type to focus every view.")
    order = detail["pitch_type"].dropna().value_counts().index
    code_of = detail.dropna(subset=["pitch_type"]).drop_duplicates("pitch_type").set_index("pitch_type")["pitch_type_code"]
    labels = {SHORT.get(code_of.get(name), name): name for name in order}
    pick = st.pills("Pitch", ["All", *labels], selection_mode="single", default="All", key=f"lab_pitch_{pid}") or "All"
    view = detail if pick == "All" else detail[detail["pitch_type"].eq(labels[pick])]
    hero(view, pick)
    tabs = st.tabs(["Summary", "Release", "Movement", "Location", "Velocity", "Approach", "Table"])
    tracked = view[view["start_speed"].notna()]
    with tabs[0]:
        if tracked.empty:
            st.info("No tracked pitches: release, movement and location maps need Triple-A (2023 on) or a tracked Single-A park.")
        else:
            a, b, c = st.columns(3, gap="medium")
            with a:
                st.markdown("**Release**")
                chart(pc.release_map(tracked, 340, legend=False), f"sum_release_{pid}")
            with b:
                st.markdown("**Movement**")
                chart(pc.movement_map(tracked, 340, legend=False), f"sum_move_{pid}")
            with c:
                st.markdown("**Location**")
                chart(pc.location_scatter(tracked, 340, legend=False), f"sum_loc_{pid}")
            swatches = {n: pc.TYPE_COLOR.get(code_of.get(n), pc.OTHER_COLOR) for n in tracked["pitch_type"].dropna().unique()}
            st.markdown("<div class='legend'>" + "".join(f"<span><i style='background:{col}'></i>{escape(str(n))}</span>" for n, col in swatches.items()) + "</div>", unsafe_allow_html=True)
    with tabs[1]:
        if tracked.empty:
            st.caption("No tracked pitches.")
        else:
            chart(pc.release_map(tracked), f"release_{pid}")
            _show(shape_table(view)[["Pitches", "Height ft", "Across ft", "Reach ft", "V angle °", "H angle °"]])
            st.caption("Arm angle and body position are not in the data: release height, side, reach and release angle are the closest.")
    with tabs[2]:
        if tracked.empty:
            st.caption("No tracked pitches.")
        else:
            chart(pc.movement_map(tracked), f"move_{pid}")
            _show(shape_table(view)[["Pitches", "Spin rpm", "Tilt", "Rise in", "Side in", "VAA °"]])
            st.caption("Tilt is the clock face of the spin axis: 12:00 is backspin. VAA is the vertical approach angle at the plate.")
    with tabs[3]:
        if tracked.empty:
            st.caption("No tracked pitches.")
        else:
            side = st.segmented_control("Against", ["All", "Lefties", "Righties"], default="All", key=f"loc_side_{pid}") or "All"
            located = tracked if side == "All" else tracked[tracked["bat_side"].eq("L" if side == "Lefties" else "R")]
            mode = st.segmented_control("Show", ["Dots", *MODES], default="Dots", key=f"loc_mode_{pid}") or "Dots"
            chart(pc.location_scatter(located) if mode == "Dots" else pc.location_heat(located, MODES[mode]), f"loc_{pid}")
            zones = attack_table(located)
            if not zones.empty:
                section("Where he attacks", "Heart is the middle of the zone, shadow its edges, chase just off the plate, waste well off it.")
                _show(zones)
    with tabs[4]:
        if tracked.empty:
            st.caption("No tracked pitches.")
        else:
            by_game = tracked.groupby(["game_date", "pitch_type", "pitch_type_code"])["start_speed"].mean().rename("Velo").reset_index()
            section("Speed by game", "Average mph of each pitch type in every outing.")
            chart(pc.velocity_by_game(by_game), f"velo_game_{pid}")
            ordered = tracked.sort_values(["game_date", "game_pk", "at_bat_index", "event_index"]).copy()
            ordered["number"] = ordered.groupby("game_pk").cumcount() + 1
            ordered["bin"] = ((ordered["number"] - 1) // 15) * 15 + 1
            fade = ordered.groupby("bin")["start_speed"].agg(["mean", "size"])
            fade = fade[fade["size"] >= 10]
            if len(fade) > 1:
                section("Speed as the game goes", "Average mph in each block of 15 pitches. A steady fall is fatigue.")
                chart(pc.plain_line([f"{int(b)}–{int(b) + 14}" for b in fade.index], fade["mean"], "Pitch of the game", "Average speed (mph)",
                                    labels=[f"{n} pitches" for n in fade["size"]]), f"velo_fade_{pid}")
    with tabs[5]:
        r = rates(additive(view.assign(_all=1), ["_all"]), floors=False).iloc[0]
        rings(ring_items(r, [("Swing rate", "Swing", "of all pitches"), ("Chase rate", "Chase", "off the plate"), ("Whiff rate", "Whiff", "of swings"),
                             ("Called + whiff", "CSW", "of all pitches"), ("First-pitch strikes", "FPS", "of first pitches"), ("Put-away rate", "PutAway", "of two-strike pitches")]))
        mix = mix_by_state(view)
        if not mix.empty:
            section("What he throws in each count", "Share of each pitch type by where the count stood.")
            colors = [pc.TYPE_COLOR.get(code_of.get(n), pc.OTHER_COLOR) for n in mix.columns]
            chart(pc.share_bars([(state, list(mix.loc[state])) for state in mix.index], list(mix.columns), colors), f"mix_state_{pid}")
        states = state_table(view)
        if not states.empty:
            section("Results by count", "")
            _show(states[["Pitches", "Swing", "Whiff", "CSW", "Zone"]].rename(columns={"CSW": "Called+whiff"}).rename_axis("Count"))
    with tabs[6]:
        mode = st.segmented_control("Table mode", ["Stuff", "Results", "Zones"], default="Stuff", key=f"lab_table_{pid}") or "Stuff"
        table = shape_table(detail) if mode == "Stuff" else results_table(detail) if mode == "Results" else zone_table(detail)
        if table.empty:
            st.caption("No tracked pitches for this table.")
        else:
            _show(table)
            st.caption("Every pitch type, whatever is picked above. Hover the table for search, column choice and download.")
    game_tables(pid, pdf, detail, "pitcher")
