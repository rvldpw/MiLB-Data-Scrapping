"""Small helpers shared by the pitcher and hitter labs on the Scouting tab."""
import pandas as pd
import streamlit as st

from dashboard.pitch_metrics import additive, rates
from dashboard.ui import chart as _chart, download_button, section

GAME_COLUMNS = ["inning", "is_top", "balls", "strikes", "outs", "pitcher_name", "batter_name", "pitch_type", "start_speed", "call", "zone",
                "plate_x", "plate_z", "spin_rate", "launch_speed", "launch_angle", "trajectory", "hit_location", "pa_event"]
RING_COLORS = ["#2a78d6", "#eb6834", "#1baf7a", "#6250d6", "#e34948", "#eda100"]  # the categorical palette, one colour a ring


def chart(fig, key):
    _chart(fig, key, bar=False)  # no toolbar on these: it would sit on top of the legend


def pct(value):
    return "N/A" if pd.isna(value) else f"{value:.1%}"


def num(value, digits=1, unit=""):
    return "N/A" if pd.isna(value) else f"{value:.{digits}f}{unit}"


def ring_items(r, spec):
    """Ring tuples for `ui.rings` from a rates row: spec is [(name, column, note)]."""
    return [(name, r.get(column, float("nan")), pct(r.get(column, float("nan"))), note, RING_COLORS[i % len(RING_COLORS)])
            for i, (name, column, note) in enumerate(spec)]


def game_tables(pid, pdf, detail, role):
    """One row per game, a way to pick a game and list its pitches, and a download of every pitch with all columns."""
    section("Game by game", "One row per game.")
    per = rates(additive(detail, ["game_pk"]), floors=False)
    games = pdf.drop_duplicates("game_pk").set_index(pdf.drop_duplicates("game_pk")["game_pk"].astype(int))
    table = pd.DataFrame({"_day": games["game_date"], "Date": games["game_date"].dt.strftime("%d %b"), "Opponent": games["opponent_name"]}).join(
        pd.DataFrame({"Pitches": per["Pitches"], "Swing": per["Swing"].map(pct), "Whiff": per["Whiff"].map(pct),
                      "Avg mph": per["Velo"].map(num), "Top mph": per["MaxVelo"].map(num), "Exit mph": per["EV"].map(num),
                      "Top exit mph": per["MaxEV"].map(num)}), how="inner").sort_values("_day", ascending=False)
    if role == "batter":
        table = table.drop(columns=["Avg mph", "Top mph"])
    if table.empty:
        st.caption("No games with pitch rows.")
        return
    st.dataframe(table.drop(columns="_day").reset_index(drop=True)[[c for c in table.columns if c not in ("_day", "Opponent")] + ["Opponent"]],
                 hide_index=True, width="stretch", height=300)
    order = list(table.index)
    game = (st.select_slider("Pick a game", options=order, format_func=lambda g: f"{table.loc[g, 'Date']} · {table.loc[g, 'Opponent']}",
                             key=f"scout_game_{pid}_{role}") if len(order) > 1 else order[0])
    pitches = detail[detail["game_pk"].eq(game)]
    st.dataframe(pitches[[c for c in GAME_COLUMNS if c in pitches]], hide_index=True, width="stretch", height=320)
    download_button(detail, f"player_{pid}_pitches.csv", "Download every pitch (all columns)", f"pitch_export_{pid}_{role}")
