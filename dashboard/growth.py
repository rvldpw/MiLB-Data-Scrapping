"""Growth: how a player is changing, against his recent games, his earlier seasons and his career.

Three views: recent games against the games before them, season by season inside the selected data, and a career by
season and level from the MLB Stats API (which reaches back before this dataset and across every level he played).
"""
import numpy as np
import pandas as pd
import requests
import streamlit as st

from dashboard import bio
from dashboard.charts import growth_line
from dashboard.metrics import enriched_line, rolling_rate, table_for
from dashboard.charts import trend
from dashboard.ui import card_name, change_delta, chart, download_button, fmt, section, stat_cards

KEYS = {"batting": ["OPS", "OBP", "SLG", "ISO", "AVG", "K_pct", "BB_pct", "BABIP"], "pitching": ["ERA", "WHIP", "K9", "BB9", "K_BB_pct", "HR9", "BABIP", "FIP_est"]}
LEVELS = {"ROK": "Rookie", "CPX": "Rookie", "A": "Single-A", "A+": "High-A", "AA": "Double-A", "AAA": "Triple-A", "MLB": "MLB"}
LEVEL_RANK = {"ROK": 0, "CPX": 0, "A": 1, "A+": 2, "AA": 3, "AAA": 4, "MLB": 5}
GOOD, BAD = "#0a5bd6", "#b25e00"  # the blue and orange text colours the dashboard uses for a move for the better or the worse


def form_cards(recent, base, kind, base_name):
    """Stat cards for the key measures over the recent games, each with its move from the baseline."""
    return [{"label": card_name(k), "value": fmt(recent.get(k), k), "delta": change_delta(recent.get(k), base.get(k), k, kind),
             "sub": f"{base_name} {fmt(base.get(k), k)}"} for k in KEYS[kind] if pd.notna(recent.get(k))]


def period_table(pdf, kind):
    """One row per season and level in the data, in time order, with games and the headline rates."""
    d = pdf.assign(_period=pdf["season"].astype(str) + " · " + pdf["team_level"].astype(str))
    t = table_for(d, kind, "_period")
    order = d.groupby("_period")[["season"]].first().join(d.groupby("_period")["game_date"].min().rename("start")).sort_values(["season", "start"])
    t = t.reindex(order.index)
    t.insert(0, "Period", t.index)
    return t.reset_index(drop=True)


def with_deltas(table, keys, kind, size=None, floor=0):
    """The table with a signed change from the previous row for each key: (display table, {column: tone per row}).

    With `size` and `floor`, a change is left blank when either row is smaller than the floor: a few games say little.
    """
    out, tones = table.copy(), {}
    big = (table[size] >= floor) if size in table else pd.Series(True, index=table.index)
    for k in keys:
        if k not in table:
            continue
        moves = [change_delta(new, old, k, kind) if now and before else None for old, new, before, now in zip(table[k].shift(1), table[k], big.shift(1, fill_value=False), big)]
        out[f"Δ {k}"] = [m[0] if m else "" for m in moves]
        tones[f"Δ {k}"] = [m[1] if m else None for m in moves]
    return out, tones


def _tone_styles(tones):
    return {col: [f"color:{GOOD};font-weight:600" if t == "good" else f"color:{BAD};font-weight:600" if t == "bad" else "" for t in col_tones] for col, col_tones in tones.items()}


@st.cache_data(ttl=3600, show_spinner=False)
def career(player_id, kind):
    """A player's year-by-year line at every level from the MLB Stats API, in time order; None if it cannot be reached."""
    group, rows = ("hitting" if kind == "batting" else "pitching"), []
    try:
        for sport in (16, 14, 13, 12, 11, 1):
            data = bio._get(f"people/{int(player_id)}/stats", stats="yearByYear", group=group, sportId=sport)
            for sp in (data["stats"][0]["splits"] if data.get("stats") else []):
                st_ = sp.get("stat", {})
                flt = lambda key: pd.to_numeric(st_.get(key), errors="coerce")
                level = sp.get("sport", {}).get("abbreviation", "")
                row = {"Season": int(sp["season"]), "Level": level, "Team": (sp.get("team") or {}).get("name", ""), "G": flt("gamesPlayed" if kind == "batting" else "gamesPitched")}
                if kind == "batting":
                    pa = flt("plateAppearances")
                    row.update({"PA": pa, "AVG": flt("avg"), "OBP": flt("obp"), "SLG": flt("slg"), "OPS": flt("ops"), "HR": flt("homeRuns"), "SB": flt("stolenBases"),
                                "K_pct": flt("strikeOuts") / pa if pa else np.nan, "BB_pct": flt("baseOnBalls") / pa if pa else np.nan})
                    row["ISO"] = row["SLG"] - row["AVG"]
                else:
                    bf = flt("battersFaced")
                    whole, _, part = str(st_.get("inningsPitched", "0")).partition(".")
                    row.update({"IP": int(whole or 0) + int(part or 0) / 3, "ERA": flt("era"), "WHIP": flt("whip"), "K9": flt("strikeoutsPer9Inn"), "BB9": flt("walksPer9Inn"),
                                "HR9": flt("homeRunsPer9"), "K_pct": flt("strikeOuts") / bf if bf else np.nan, "BB_pct": flt("baseOnBalls") / bf if bf else np.nan})
                    row["K_BB_pct"] = row["K_pct"] - row["BB_pct"]
                rows.append(row)
    except (requests.RequestException, ValueError, KeyError, IndexError, TypeError):
        return None
    if not rows:
        return pd.DataFrame()
    t = pd.DataFrame(rows)
    t["_rank"] = t["Level"].map(LEVEL_RANK).fillna(0)
    return t.sort_values(["Season", "_rank"]).drop(columns="_rank").reset_index(drop=True)


def render(kind, pid, pdf, line, cohort):
    ordered = pdf.sort_values(["game_date", "game_pk"])
    section("Recent games", "The last games against the ones before them, with each move marked for the better or the worse.")
    if len(ordered) < 8:
        st.caption("Needs at least 8 games in view.")
    else:
        sizes = [n for n in (5, 10, 20) if len(ordered) >= 2 * n] or [max(len(ordered) // 2, 1)]
        window = st.segmented_control("Last", sizes, format_func=lambda n: f"{n} games", default=sizes[min(1, len(sizes) - 1)], key=f"growth_window_{kind}") or sizes[0]
        against = st.segmented_control("Against", ["The games before", "The whole view"], default="The games before", key=f"growth_against_{kind}") or "The games before"
        recent_rows = ordered.tail(window)
        base_rows = ordered.iloc[:-window] if against == "The games before" else ordered
        recent, base = enriched_line(recent_rows, kind, cohort), enriched_line(base_rows, kind, cohort)
        stat_cards(form_cards(recent, base, kind, "Before" if against == "The games before" else "View")[:4], cols=4)
        rest = form_cards(recent, base, kind, "Before" if against == "The games before" else "View")[4:]
        if rest:
            stat_cards(rest, cols=4)
        metric = st.segmented_control("Trend", [k for k in KEYS[kind] if k in recent and pd.notna(recent[k])][:5], format_func=card_name, default=KEYS[kind][0], key=f"growth_metric_{kind}") or KEYS[kind][0]
        chart(trend(rolling_rate(pdf, kind, window, metric), metric, line.get(metric)), f"growth_trend_{kind}")
        st.caption(f"Each point covers the last {window} games. The line is the whole view.")

    section("Season by season in this data", "Each season and level in the selected seasons, with the move from the row before.")
    periods = period_table(pdf, kind)
    if len(periods) < 2:
        st.caption("Select more than one season in the sidebar, or open the career below.")
    else:
        keys = KEYS[kind][:4]
        shown, tones = with_deltas(periods, keys, kind, "PA" if kind == "batting" else "IP", 50 if kind == "batting" else 15)
        cols = ["Period", "G", "PA" if kind == "batting" else "IP"] + [c for k in keys if k in shown for c in (k, f"Δ {k}")]
        styled = shown[cols].style.apply(lambda col: _tone_styles(tones).get(col.name, [""] * len(col)), axis=0).format(
            {k: (lambda v, k=k: fmt(v, k)) for k in keys if k in shown} | {"G": "{:.0f}", ("PA" if kind == "batting" else "IP"): (lambda v: fmt(v, "IP") if kind == "pitching" else f"{v:.0f}")})
        st.dataframe(styled, hide_index=True, width="stretch")

    section("Career by season", "Every level he has played, from the MLB Stats API: it reaches back before this data and across levels.")
    if st.button("Load career", key=f"career_load_{kind}_{pid}"):
        st.session_state[f"career_{kind}_{pid}"] = career(pid, kind)
    if f"career_{kind}_{pid}" in st.session_state:
        rows = st.session_state[f"career_{kind}_{pid}"]
        if rows is None:
            st.warning("Could not reach the MLB Stats API.")
        elif rows.empty:
            st.caption("No minor-league or MLB seasons on record.")
        else:
            keys = KEYS[kind][:5]
            shown, tones = with_deltas(rows, keys, kind, "PA" if kind == "batting" else "IP", 50 if kind == "batting" else 15)
            shown.insert(2, "Move", ["" if i == 0 else "↑ level" if LEVEL_RANK.get(l, 0) > LEVEL_RANK.get(shown["Level"].iloc[i - 1], 0)
                                     else "↓ level" if LEVEL_RANK.get(l, 0) < LEVEL_RANK.get(shown["Level"].iloc[i - 1], 0) else "" for i, l in enumerate(shown["Level"])])
            size = "PA" if kind == "batting" else "IP"
            cols = ["Season", "Level", "Move", "Team", "G", size] + [c for k in keys if k in shown for c in (k, f"Δ {k}")]
            styled = shown[cols].style.apply(lambda col: _tone_styles(tones).get(col.name, [""] * len(col)), axis=0).format(
                {k: (lambda v, k=k: fmt(v, k)) for k in keys if k in shown} | {"G": "{:.0f}", size: (lambda v: fmt(v, "IP") if kind == "pitching" else f"{v:.0f}")})
            metric = st.segmented_control("Chart", [k for k in keys if k in shown], format_func=card_name, default=keys[0], key=f"career_metric_{kind}_{pid}") or keys[0]
            floor = 50 if kind == "batting" else 15
            plotted = rows[rows[size] >= floor]
            if len(plotted) >= 2:
                chart(growth_line(plotted, metric, kind), f"career_chart_{kind}_{pid}")
                st.caption(f"The chart leaves out seasons under {floor} {'PA' if kind == 'batting' else 'IP'}: a few games would swing it.")
            st.dataframe(styled, hide_index=True, width="stretch")
            st.caption("Δ is the change from the row above, left blank when either row is under 50 PA or 15 IP. Blue is a move for the better, orange for the worse.")
            download_button(rows, f"player_{pid}_career_{kind}.csv", "Download career table", f"career_export_{kind}_{pid}")
