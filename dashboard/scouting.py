"""The Scouting tab of the player page: tool grades, strengths and weaknesses, role, risk, pitch detail and a report."""
import numpy as np
import pandas as pd
import requests
import streamlit as st

from dashboard import bio, hitter_lab, pitch_charts as pc, pitcher_lab
from dashboard.labkit import chart, num, pct
from dashboard.data_loader import (FIELDING_PATTERN, fielding_paths, league_pitch_paths, league_pitch_rates, load_fielding, pitch_paths,
                                   player_pitches, server_token)
from dashboard.fielding import scout_fielder
from dashboard.metrics import line_for
from dashboard.pitch_metrics import scout, risk_flags, situations, with_speed, velocity_change
from dashboard.ui import section, key_facts, coverage, grade_tiles, trait_cards, flag_list

MIN_SAMPLE = {"batting": ("PA", 100), "pitching": ("IP", 20)}  # peers need at least this much to set the bar


@st.cache_data(ttl=600, show_spinner=False)
def transactions(player_id):
    """Recent roster moves for a player (trades, waivers, signings, selections) from the MLB Stats API; None if unreachable."""
    try:
        rows = bio._get("transactions", playerId=int(player_id)).get("transactions", [])
    except (requests.RequestException, ValueError):
        return None
    return pd.DataFrame([{"Date": t.get("date"), "Move": t.get("typeDesc"), "From": (t.get("fromTeam") or {}).get("name"),
                          "To": (t.get("toTeam") or {}).get("name"), "Note": t.get("description")} for t in rows]
                        ).sort_values("Date", ascending=False) if rows else pd.DataFrame(columns=["Date", "Move", "From", "To", "Note"])


def _fielding(ctx, src, pid):
    """Field and Arm for a hitter: scout_fielder's result, or None when the source has no fielding table or it cannot be read."""
    token = server_token()
    try:
        files = league_pitch_paths(fielding_paths(ctx.source, ctx.location, ctx.revision, token), ctx.seasons, ctx.league_id, FIELDING_PATTERN)
        if not files:
            return None
        rows = load_fielding(ctx.source, ctx.location, ctx.revision, files, token)
    except Exception:
        return None
    rows = rows[rows["game_pk"].isin(src["game_pk"].astype("int64")) & rows["player_id"].isin(src["player_id"].astype("int64"))]
    return scout_fielder(rows, int(pid))


def _league_table(ctx, role, src, population):
    """Per-player pitch rates for everyone in view and the files they came from; (None, ()) when the source has no pitch tables."""
    token = server_token()
    files = league_pitch_paths(pitch_paths(ctx.source, ctx.location, ctx.revision, token), ctx.seasons, ctx.league_id)
    if not files:
        return None, ()
    games, players = np.sort(src["game_pk"].astype("int64").unique()), np.sort(population["player_id"].astype("int64").unique())
    return league_pitch_rates(ctx.source, ctx.location, ctx.revision, files, role, games, players, token), files


@st.fragment  # the controls below rerun only this tab, not the whole page
def render(ctx, kind, pid, pdf, src, population, line, bio_row):
    name = pdf.iloc[-1]["player_full_name"]
    role = "pitcher" if kind == "pitching" else "batter"
    size, floor = MIN_SAMPLE[kind][0], st.session_state.get(f"peer_min_{kind}", MIN_SAMPLE[kind][1])  # the Performance tab's own setting
    section("Scouting", "Everything here compares this player with others at the same level, league and dates.")
    league, files, detail = None, (), pd.DataFrame()
    try:
        with st.spinner("Reading pitch tables…"):
            league, files = _league_table(ctx, role, src, population)
            if files:
                detail = player_pitches(ctx.source, ctx.location, ctx.revision, files, pid, role, server_token())
                detail = detail[detail["game_pk"].isin(pdf["game_pk"].astype(int))]
    except Exception:
        st.error("Could not read the pitch tables. Check the source, then refresh it.")
    eligible = population[population[size].ge(floor)].set_index("player_id")
    eligible.index = eligible.index.astype(int)
    peers = eligible.join(league, how="left") if league is not None else eligible
    peers = with_speed(peers) if kind == "batting" else peers
    mine = league.loc[pid].to_dict() if league is not None and pid in league.index else {}
    own = with_speed({**line, **mine}) if kind == "batting" else {**line, **mine}
    measures, grades = scout(own, peers, kind)
    notes, field_line, field_group = {}, pd.DataFrame(), None
    if kind == "batting":
        fielded = _fielding(ctx, src, pid)
        if fielded:
            field_measures, field_grades, notes, field_line, field_group = fielded
            measures, grades = pd.concat([measures, field_measures], ignore_index=True), {**grades, **field_grades}
    if league is None:
        coverage("No pitch-by-pitch rows for these games. Grades use box-score results only.")
    elif not mine.get("Tracked", 0):
        coverage("This level and year have no pitch tracking: speed, spin, location and exit speed are missing.")

    section("Tool grades", "20-80 scale: 50 is average for the level, each 10 points is one standard deviation.")
    grade_tiles(grades, notes)
    if any(pd.notna(v) for v in grades.values()):
        st.caption(f"Against {len(eligible)} peers with {floor}+ {'plate appearances' if kind == 'batting' else 'innings'}."
                   + (" Speed is steals and triples, a stand-in: sprint speed is not in the data." if kind == "batting" else ""))
        if field_group:
            st.caption(f"Field and Arm: ranked among {field_group} fielders. Chances depend on the pitching staff.")
    else:
        st.info("Too few peers to grade. Lower the peer minimum on the Performance tab or widen the dates.")
    if measures["rank"].notna().any():
        section("Where he ranks", "Dot: rank among peers, 100 best. Line: the average.")
        chart(pc.rank_bars(measures), "scout_ranks")
    strengths = measures[measures["side"].eq("Strength")].sort_values("rank", ascending=False)
    weaknesses = measures[measures["side"].eq("Weakness")].sort_values("rank")
    tag = lambda r, top: f"{'top' if top else 'bottom'} {max(1, round((100 - r) if top else r))}%"
    trait_cards([(r["measure"], r["value"], tag(r["rank"], True)) for _, r in strengths.head(5).iterrows()],
                [(r["measure"], r["value"], tag(r["rank"], False)) for _, r in weaknesses.head(5).iterrows()])

    section("Role and risk", "")
    _role_facts(kind, pdf, detail)
    flags = risk_flags(line, kind, pd.Series(mine), detail)
    flag_list(flags)

    if not field_line.empty:
        section("Fielding", "Every position he played in these games.")
        percent = st.column_config.NumberColumn(format="percent")
        st.dataframe(field_line.dropna(axis=1, how="all"), width="stretch", column_config={"Fld %": percent, "Caught %": percent})

    section("Approach and competitiveness", "Stand-ins from results. Work habits and learning need a scout's eyes.")
    _approach(kind, pdf, detail)

    if not detail.empty:
        pitcher_lab.render(pid, pdf, detail) if kind == "pitching" else hitter_lab.render(pid, pdf, detail, league)
    elif files:
        st.info("No pitch rows for this player in the selected dates.")

    section("Roster moves", "Trades, waivers, signings and selections, live from the MLB Stats API.")
    if st.button("Load roster moves", key=f"moves_load_{pid}"):
        st.session_state[f"moves_{pid}"] = transactions(pid)
    if f"moves_{pid}" in st.session_state:
        moves = st.session_state[f"moves_{pid}"]
        if moves is None:
            st.warning("Could not reach the MLB Stats API.")
        elif moves.empty:
            st.caption("No roster moves on record.")
        else:
            st.dataframe(moves, hide_index=True, width="stretch", height=260)

    _report(ctx, kind, pid, name, grades, strengths, weaknesses, flags, bio_row)


def _role_facts(kind, pdf, detail):
    if kind == "pitching":
        starts = pdf[pdf["pitching_GS"].fillna(0) > 0]
        share = len(starts) / max(len(pdf), 1)
        label = "Starter" if share >= .7 else "Reliever" if share <= .2 else "Mixed"
        per_start = starts["pitching_outs"].mean() / 3 if len(starts) else np.nan
        pitches = starts["pitching_PI"].mean() if len(starts) else np.nan
        key_facts([("Role", label), ("Appearances", f"{len(pdf)}"), ("Starts", f"{len(starts)}"),
                   ("Innings a start", num(per_start)), ("Pitches a start", num(pitches, 0)),
                   ("Fastball change", num(velocity_change(detail), 1, " mph"))])
    else:
        slots = pdf["lineup_order"].dropna() // 100 if "lineup_order" in pdf else pd.Series(dtype=float)
        spots = pdf["player_position"].value_counts()
        key_facts([("Main position", spots.index[0] if len(spots) else "N/A"),
                   ("Positions", ", ".join(f"{p} {n}" for p, n in spots.head(4).items()) or "N/A"),
                   ("Lineup spot", f"{slots.mode().iloc[0]:.0f}" if len(slots) else "N/A"),
                   ("Games", f"{pdf['game_pk'].nunique()}")])


def _approach(kind, pdf, detail):
    """First against second half of his games, plus results with runners on and late in close games."""
    ordered = pdf.sort_values(["game_date", "game_pk"])
    if len(ordered) >= 10:
        half = len(ordered) // 2
        first, last = line_for(ordered.iloc[:half], kind), line_for(ordered.iloc[half:], kind)
        last_key, digits = ("OPS", 3) if kind == "batting" else ("ERA", 2)
        rows = [("Strikeout rate", "K_pct", pct), ("Walk rate", "BB_pct", pct), (last_key, last_key, lambda v: num(v, digits))]
        st.dataframe(pd.DataFrame([{"Measure": label, "First half": show(first[k]), "Second half": show(last[k]),
                                    "Change": show(last[k] - first[k])} for label, k, show in rows]), hide_index=True, width="stretch")
    else:
        st.caption("Needs 10 games to compare halves.")
    table = situations(detail)
    if table.empty:
        st.caption("Situation splits need pitch tables.")
        return
    for column in ("AVG", "OBP", "SLG", "OPS"):
        table[column] = table[column].map(lambda v: "N/A" if pd.isna(v) else f"{v:.3f}")
    st.dataframe(table, hide_index=True, width="stretch")
    st.caption("RISP: runners in scoring position. Late, close: 7th inning on, within 2 runs.")


def _report(ctx, kind, pid, name, grades, strengths, weaknesses, flags, bio_row):
    section("Scouting report", "Add what the data cannot show, then download.")
    notes = {key: st.text_area(title, key=f"scout_{key}_{pid}_{kind}", height=80) for key, title in (
        ("makeup", "Makeup and competitiveness"), ("habits", "Work habits and learning"), ("plan", "Acquisition recommendation"))}
    out = [f"# {name} · scouting report", "", f"{ctx.description} · {ctx.start} to {ctx.end}", ""]
    for key in ("age", "height", "weight", "bats", "throws", "current_team"):
        value = bio_row.get(key)
        if value is not None and pd.notna(value) and value != "":
            out.append(f"- {key.replace('_', ' ').title()}: {value}")
    out += ["", "## Tool grades (20-80)"] + [f"- {tool}: {g if pd.notna(g) else 'N/A'}" for tool, g in grades.items()]
    out += ["", "## Strengths"] + [f"- {r['measure']}: {r['value']}" for _, r in strengths.iterrows()] + ["", "## Weaknesses"]
    out += [f"- {r['measure']}: {r['value']}" for _, r in weaknesses.iterrows()] + ["", "## Risk"] + [f"- {f}" for f in flags]
    out += ["", "## Makeup and competitiveness", notes["makeup"], "", "## Work habits and learning", notes["habits"],
            "", "## Recommendation", notes["plan"], "",
            "Grades rank the player against peers in this view. Small samples are not stable skill estimates."]
    st.download_button("Download scouting report", "\n".join(out).encode(), f"scouting_{pid}.md", "text/markdown", key=f"scout_report_{pid}_{kind}")
