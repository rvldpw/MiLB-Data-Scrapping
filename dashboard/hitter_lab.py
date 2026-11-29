"""The hitter's lab: contact quality cards, then Contact, Approach, Zones, Splits and Games views."""
import numpy as np
import pandas as pd
import streamlit as st

from dashboard import pitch_charts as pc
from dashboard.labkit import chart, game_tables, num, pct, ring_items
from dashboard.pitch_metrics import additive, attack_table, rates, split_lines, state_table
from dashboard.pitcher_lab import MODES, _show
from dashboard.ui import rings, section, stat_cards

TYPE_PARTS = [("Ground ball", "GB", "#2a78d6"), ("Line drive", "LD", "#eb6834"), ("Fly ball", "FB", "#1baf7a"), ("Popup", "PU", "#eda100")]
DIRECTION_PARTS = [("Pull", "Pull", "#0062cc"), ("Center", "Center", "#6cb4ff"), ("Opposite", "Oppo", "#cfe4ff")]


def _profile(r, league, parts):
    """Two stacked bars of the same parts: his shares and the league's average hitter, skipping a row with no data."""
    rows = []
    for label, row in (("He", r), ("League", league)):
        shares = [row.get(key, np.nan) for _, key, _ in parts]
        if all(pd.notna(v) for v in shares):
            rows.append((label, shares))
    return rows


def render(pid, pdf, detail, league):
    section("Batted balls and approach", "Every pitch he saw in these games.")
    r = rates(additive(detail.assign(_all=1), ["_all"])).iloc[0]
    exit_speeds = pd.to_numeric(detail["launch_speed"], errors="coerce").dropna()
    top_tenth = exit_speeds.quantile(.9) if len(exit_speeds) >= 25 else np.nan
    cards = [("Exit speed", num(r["EV"], 1, " mph")), ("Top 10% exit", num(top_tenth, 1, " mph")), ("Max exit", num(r["MaxEV"], 1, " mph")),
             ("Launch angle", num(r["AvgLA"], 1, "°")), ("Barrel rate", pct(r["Barrel"])), ("Hard hit 95+", pct(r["HardHit"])), ("Sweet spot", pct(r["SweetSpot"]))]
    cards = [c for c in cards if c[1] != "N/A"]  # a measure the park or the sample cannot give is left out, not shown as N/A
    for start in range(0, len(cards), 4):
        stat_cards([{"label": label, "value": value} for label, value in cards[start:start + 4]], cols=4)
    if not cards:
        st.caption("Not enough balls in play for contact-quality measures.")
    tabs = st.tabs(["Contact", "Approach", "Zones", "Splits", "Games"])
    balls = detail[detail["hit_x"].notna()]
    with tabs[0]:
        if balls.empty:
            st.caption("No balls in play with a hit location.")
        else:
            a, b = st.columns(2, gap="large")
            with a:
                st.markdown("**Exit speed and launch angle**")
                st.caption("Distance from the centre is exit speed, direction is launch angle, colour is the result. Shaded corner: barrel zone.")
                chart(pc.ev_la_polar(balls), f"polar_{pid}")
            with b:
                st.markdown("**Spray chart**")
                color = st.segmented_control("Colour by", ["Type of contact", "Exit speed"], default="Type of contact", key=f"spray_{pid}") or "Type of contact"
                chart(pc.spray_chart(balls, color), f"spray_chart_{pid}")
        league_means = league.mean(numeric_only=True) if league is not None else pd.Series(dtype=float)
        for title, parts in (("Kind of contact", TYPE_PARTS), ("Direction", DIRECTION_PARTS)):
            rows = _profile(r, league_means, parts)
            if rows:
                section(title, "Share of balls in play. League is the average hitter in this view.")
                chart(pc.share_bars(rows, [p[0] for p in parts], [p[2] for p in parts]), f"profile_{title}_{pid}")
    with tabs[1]:
        rings(ring_items(rates(additive(detail.assign(_all=1), ["_all"]), floors=False).iloc[0],
                         [("Swing rate", "Swing", "of pitches seen"), ("Zone swing", "ZSwing", "of pitches in the zone"), ("Chase rate", "Chase", "off the plate"),
                          ("Contact rate", "Contact", "of swings"), ("Zone contact", "ZContact", "in the zone"), ("Whiff rate", "Whiff", "of swings")]))
        states = state_table(detail)
        if not states.empty:
            section("By count", "What he did with the count at each stage.")
            _show(states[["Pitches", "Swing", "Whiff", "Contact", "EV"]].rename(columns={"EV": "Exit mph"}).rename_axis("Count"))
        section("By pitch type", "Needs tracked pitch types.")
        kinds = split_lines(detail, "pitch_type").drop(index="", errors="ignore")
        if kinds.empty or detail["pitch_type"].isna().all():
            st.caption("No tracked pitch types for this player.")
        else:
            kinds = kinds.sort_values("Pitches", ascending=False)
            _show(pd.DataFrame({"Pitches": kinds["Pitches"].astype(int), "Swing": kinds["Swing"], "Whiff": kinds["Whiff"], "Contact": kinds["Contact"], "Exit mph": kinds["EV"],
                                "Hard hit": kinds["HardHit"], "Barrel": kinds["Barrel"]}).rename_axis("Pitch"))
    with tabs[2]:
        tracked = detail[detail["plate_x"].notna()]
        if tracked.empty:
            st.caption("No tracked pitches for this player.")
        else:
            mode = st.segmented_control("Show", list(MODES), default="Whiff %", key=f"zone_mode_{pid}") or "Whiff %"
            chart(pc.location_heat(tracked, MODES[mode]), f"zone_{pid}")
            zones = attack_table(tracked)
            if not zones.empty:
                section("Where he is attacked", "Heart is the middle of the zone, shadow its edges, chase just off the plate, waste well off it.")
                _show(zones)
    with tabs[3]:
        section("Against lefties and righties", "Plate-appearance results and pitch rates.")
        hand = split_lines(detail, "pitcher_hand")
        if not hand.empty:
            shown = pd.DataFrame({"PA": hand["PA"].astype(int), "AVG": hand["AVG"], "OBP": hand["OBP"], "SLG": hand["SLG"], "Whiff": hand["Whiff"], "Exit mph": hand["EV"]})
            shown.index = shown.index.map({"L": "Lefties", "R": "Righties"}.get).rename("vs")
            _show(shown[shown.index.notna()], AVG=st.column_config.NumberColumn("AVG", format="%.3f"), OBP=st.column_config.NumberColumn("OBP", format="%.3f"),
                  SLG=st.column_config.NumberColumn("SLG", format="%.3f"))
        section("Against pitch families", "Fastballs, breaking balls and offspeed.")
        family = split_lines(detail, "family")
        family = family[family.index.isin(["Fastball", "Breaking", "Offspeed"])] if not family.empty else family
        if family.empty or detail["pitch_type"].isna().all():
            st.caption("No tracked pitch types for this player.")
        else:
            _show(pd.DataFrame({"Pitches": family["Pitches"].astype(int), "Swing": family["Swing"], "Whiff": family["Whiff"], "Exit mph": family["EV"],
                                "Hard hit": family["HardHit"]}).rename_axis("vs"))
    with tabs[4]:
        game_tables(pid, pdf, detail, "batter")
