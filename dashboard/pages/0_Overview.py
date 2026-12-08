import numpy as np
import pandas as pd
import streamlit as st

from dashboard import bio
from dashboard.assets import player_photo_url, team_logo_url, team_logo_html
from dashboard.context import context_note
from dashboard import charts
from dashboard.glossary import label, code
from dashboard.metrics import (player_table, line_for, team_table, game_results, standings_path, league_by_month,
                               expected_win_pct, season_path)
from dashboard.ui import (hero, section, stat_cards, chart, fmt, download_button, player_grid, club_cards, key_facts,
                          metric_columns, rings)

ctx = st.session_state["_context"]
hero("Overview", "League leaders, how the league plays, and the race between clubs.")
context_note(ctx)
both = pd.concat([ctx.batting, ctx.pitching], ignore_index=True)
pick, floor_col, _ = st.columns([1, 1, 2], gap="medium", vertical_alignment="bottom")
with pick:
    mode = st.segmented_control("Show", ["Batting", "Pitching"], default="Batting", key="overview_kind")
kind = "pitching" if mode == "Pitching" else "batting"
src = ctx.batting if kind == "batting" else ctx.pitching
if src.empty:
    st.info("No appearances in this group for these dates.")
    st.stop()
players = player_table(src, kind)
sample_key = "PA" if kind == "batting" else "IP"
with floor_col:
    minimum = st.number_input("Min. plate appearances" if kind == "batting" else "Min. innings",
                              min_value=0, value=0 if ctx.source == "Included sample" else 100 if kind == "batting" else 20,
                              step=5, key=f"overview_min_{kind}", help="Hides small samples. Not an official qualifying rule.")
pooled = line_for(src, kind)
headline = "OPS" if kind == "batting" else "ERA"
stat_cards([
    {"label": "Games", "value": f"{both['game_pk'].nunique():,}", "sub": "Unique games on file", "icon": "games"},
    {"label": "Players", "value": f"{src['player_id'].nunique():,}", "sub": "Batters" if kind == "batting" else "Pitchers", "icon": "players"},
    {"label": "Teams", "value": f"{src['team_id'].nunique():,}", "sub": ctx.league, "icon": "teams"},
    {"label": f"League {headline}", "value": fmt(pooled[headline], headline),
     "sub": "On-base plus slugging" if kind == "batting" else "Earned runs per 9", "icon": "rate"},
])
qualified = players[players[sample_key].ge(minimum)].copy()
unit = "plate appearances" if kind == "batting" else "innings"
if qualified.empty and not players.empty:
    st.warning(f"No player reaches {minimum:,} {unit} in this selection. The most by anyone is "
               f"{fmt(players[sample_key].max(), sample_key)}, so lower the minimum above to see them.")
metric_options = ["OPS", "OBP", "ISO", "HR", "BB_pct", "K_pct"] if kind == "batting" else ["ERA", "WHIP", "K_BB_pct", "K9", "BB9"]
games = game_results(ctx.batting, ctx.pitching)
players_tab, charts_tab, league_tab, teams_tab = st.tabs(["Players", "Charts", "League", "Teams"])

with players_tab:
    section("Players", "Tap a card to open that player. The chip is where he plays today.")
    find_col, sort_col = st.columns([1, 2], gap="medium")
    with find_col:
        query = st.text_input("Find a player", placeholder="Type a name", key=f"overview_find_{kind}").strip()
    with sort_col:
        sort_key = st.pills("Rank by", metric_options, format_func=code, selection_mode="single", default=metric_options[0],
                            key=f"overview_sort_{kind}") or metric_options[0]
    ascending = sort_key in ("ERA", "WHIP", "BB9") or (sort_key == "K_pct" and kind == "batting")
    ranked = qualified.sort_values(sort_key, ascending=ascending, na_position="last")
    # A search looks through everyone, so a player under the minimum can still be found.
    listing = players[players["Player"].str.contains(query, case=False, regex=False, na=False)].sort_values(sample_key, ascending=False) if query else ranked
    if query and listing.empty:
        st.info("No player with that name in this league and these dates.")
    grid_key = f"lead_{kind}"
    head = listing.head(st.session_state.get(f"{grid_key}_n", 12))
    now = bio.get_bios(head["player_id"], with_roster=False).set_index("player_id")["current_level"]
    player_grid(listing, kind, grid_key, chips={int(p): bio.level_chip_html(level) for p, level in now.items()},
                paths=season_path(src[src["player_id"].isin(head["player_id"])], kind), peers=qualified, ranked=not query, big=sort_key)
    with st.expander(f"Full table · top {min(len(ranked), 250)}"):
        cols = ["player_id", "team_id", "Player", "Team", "G", "PA", "AVG", "OBP", "SLG", "OPS", "HR", "BB_pct", "K_pct"] if kind == "batting" else ["player_id", "team_id", "Player", "Team", "G", "IP", "ERA", "WHIP", "K9", "BB9", "K_BB_pct"]
        shown = ranked.reindex(columns=cols).head(250).copy()
        for key in shown.columns:
            if key not in ("Player", "Team", "player_id", "team_id"):
                shown[key] = shown[key].map(lambda v, k=key: fmt(v, k))
        shown.insert(0, "#", range(1, len(shown) + 1))
        shown.insert(1, "Photo", shown["player_id"].map(player_photo_url))
        shown.insert(4, "Logo", shown["team_id"].map(team_logo_url))
        lead = ["#", "Photo", "Player", "Logo", "Team"]
        st.dataframe(shown, hide_index=True, width="stretch", height=460,
                     column_order=lead + [c for c in shown.columns if c not in (*lead, "player_id", "team_id")],
                     column_config=metric_columns(shown.columns, {
                         "Photo": st.column_config.ImageColumn("", width="small"), "Logo": st.column_config.ImageColumn("", width="small"),
                         "#": st.column_config.NumberColumn(width="small")}))
        download_button(ranked, f"{ctx.tag}_{ctx.league_id}_{kind}_leaderboard.csv", "Download full leaderboard", "overview_export")

with charts_tab:
    section("League averages", ctx.description)
    keys = ["AVG", "OBP", "SLG", "OPS", "BB_pct", "K_pct"] if kind == "batting" else ["ERA", "WHIP", "K9", "BB9", "K_pct", "BB_pct"]
    key_facts([(label(k), fmt(pooled[k], k)) for k in keys])
    if qualified.empty:
        st.info("No player reaches the minimum above, so there is nothing to plot.")
    else:
        section("Power vs. strikeouts" if kind == "batting" else "FIP vs. strikeouts minus walks", "One dot per player. Bigger, darker dots played more; the lines are the middle.")
        chart(charts.scatter_field(qualified, kind), "overview_landscape")
        st.caption("Lower right is best: fewer strikeouts, more power." if kind == "batting" else "Upper right is best: more strikeouts than walks and a lower FIP.")
        section("Compare any two measures", "Pick one for each axis. Same dots: bigger and darker played more.")
        explore = {"OPS": "OPS", "OBP": "OBP", "SLG": "SLG", "ISO": "ISO", "AVG": "AVG", "BABIP": "BABIP", "K_pct": "K %", "BB_pct": "BB %", "wOBA": "wOBA"} if kind == "batting" \
            else {"ERA": "ERA", "FIP_est": "FIP", "WHIP": "WHIP", "K9": "K/9", "BB9": "BB/9", "HR9": "HR/9", "K_pct": "K %", "BB_pct": "BB %", "K_BB_pct": "K−BB %"}
        explore = {k: v for k, v in explore.items() if k in qualified}
        xs, ys = st.columns(2, gap="large")
        with xs:
            ex = st.pills("Across", list(explore), format_func=explore.get, selection_mode="single", default=list(explore)[min(6, len(explore) - 1)], key=f"explore_x_{kind}")
        with ys:
            ey = st.pills("Up", list(explore), format_func=explore.get, selection_mode="single", default=list(explore)[0], key=f"explore_y_{kind}")
        if ex and ey and ex != ey:
            lower_better = ey in ("ERA", "FIP_est", "WHIP", "BB9", "HR9", "BB_pct", "K_pct") and not (kind == "pitching" and ey == "K_pct")
            chart(charts.explorer(qualified, ex, ey, kind, invert_y=lower_better), f"overview_explorer_{kind}")
            st.caption("The axis is flipped where lower is better, so up is always the good end." if lower_better else "Up and to the right are higher values.")
        elif ex and ey:
            st.caption("Pick two different measures.")

with league_tab:
    section("Where the league sits", f"Every player with at least {minimum:,} {unit}.")
    spread_key = st.segmented_control("Metric", [k for k in metric_options if k != "HR"], format_func=code,
                                      default=metric_options[0], key=f"overview_spread_{kind}") or metric_options[0]
    values = qualified[spread_key].dropna() if spread_key in qualified else pd.Series(dtype=float)
    if len(values) < 5:
        st.info("A spread needs at least five players. Lower the minimum above.")
    else:
        better_low = spread_key in ("ERA", "WHIP", "BB9") or (spread_key == "K_pct" and kind == "batting")
        best, worst = (values.quantile(.1), values.quantile(.9)) if better_low else (values.quantile(.9), values.quantile(.1))
        chart(charts.distribution(values, spread_key), "overview_spread")
        key_facts([("Players", f"{len(values):,}"), ("Best tenth from", fmt(best, spread_key)), ("Middle", fmt(values.median(), spread_key)),
                   ("Weakest tenth from", fmt(worst, spread_key)),
                   ("Middle half", f"{fmt(values.quantile(.25), spread_key)} – {fmt(values.quantile(.75), spread_key)}")])

    months = league_by_month(ctx.batting, ctx.pitching)
    if not games.empty:
        decided = games[games["result"].isin(["W", "L"])]
        home = decided[decided["is_home"].eq(True)]
        once = games.drop_duplicates("game_pk")
        section("How games go", "Shares of all games in this selection.")
        home_win = np.nan if home.empty else home["result"].eq("W").mean()
        one_run, blowout = once["Margin"].abs().eq(1).mean(), once["Margin"].abs().ge(5).mean()
        shutout = (once["team_score"].eq(0) | once["opponent_score"].eq(0)).mean()
        rings([("Home teams win", home_win, "N/A" if pd.isna(home_win) else f"{home_win:.0%}", "of decided games", "#007aff"),
               ("One-run games", one_run, f"{one_run:.0%}", "of all games", "#ff9500"),
               ("Decided by 5+", blowout, f"{blowout:.0%}", "of all games", "#5856d6"),
               ("Shutouts", shutout, f"{shutout:.0%}", "of all games", "#1baf7a")])
        key_facts([("Runs per team game", fmt(games["team_score"].mean(), digits=2)), ("Games", f"{once.shape[0]:,}")])
    if len(months) > 1:
        section("Through the season", "Scoring and plate discipline, month by month.")
        a, b = st.columns(2, gap="large")
        with a:
            chart(charts.month_bars(months, "R_G", "Runs per team game"), "overview_month_runs")
        with b:
            chart(charts.month_lines(months, ["K_pct", "BB_pct"]), "overview_month_rates")

with teams_tab:
    teams = team_table(ctx.batting, ctx.pitching)
    if teams.empty:
        st.info("No team results in this selection.")
    else:
        teams = teams.sort_values("W_pct", ascending=False, na_position="last")
        decided = teams["W"] + teams["L"]
        teams["xW"] = (expected_win_pct(teams["RS"].astype(float), teams["RA"].astype(float)) * decided).round()
        teams["Luck"] = teams["W"] - teams["xW"]
        path = standings_path(games)
        tracks = path.groupby("team_id")["Over"].apply(list)
        section("The race", "Wins minus losses through the season. Chip: runs scored minus allowed.")
        club_cards([{"logo": team_logo_html(r.team_id, 26), "name": r.Team, "record": f"{r.W}–{r.L}", "margin": r.Margin,
                     "diff": "N/A" if pd.isna(r.Margin) else f"{r.Margin:+.0f}", "path": tracks.get(r.team_id, [])}
                    for r in teams.itertuples()])
        section("Scoring and prevention", "Dotted lines are the league. Green clubs outscore their opponents.")
        chart(charts.team_quadrant(teams), "overview_quadrant")
        section("Standings", "Expected wins come from runs scored and allowed. Luck is wins above that.")
        team_cols = ["Team", "Games", "W", "L", "W_pct", "RS", "RA", "Margin", "xW", "Luck", "OPS", "ERA", "WHIP"]
        board = teams.reindex(columns=["team_id", *team_cols])
        for key in ("W_pct", "OPS", "ERA", "WHIP"):
            board[key] = board[key].map(lambda v, k=key: fmt(v, k))
        for key in ("xW", "Luck", "Margin"):
            board[key] = board[key].map(lambda v, k=key: "N/A" if pd.isna(v) else f"{v:+.0f}" if k != "xW" else f"{v:.0f}")
        board.insert(1, "Logo", board["team_id"].map(team_logo_url))
        st.dataframe(board, hide_index=True, width="stretch",
                     column_order=[c for c in board.columns if c != "team_id"],
                     column_config=metric_columns(board.columns, {
                         "Logo": st.column_config.ImageColumn("", width="small"),
                         "Games": st.column_config.Column("G", help="Games on file"),
                         "W_pct": st.column_config.Column("Win %", help="Wins as a share of decided games"),
                         "RS": st.column_config.Column("RS", help="Runs scored"), "RA": st.column_config.Column("RA", help="Runs allowed"),
                         "Margin": st.column_config.Column("Diff", help="Runs scored minus runs allowed"),
                         "xW": st.column_config.Column("Exp. W", help="Wins a club with these runs usually has (Pythagorean expectation, exponent 1.83)"),
                         "Luck": st.column_config.Column("Luck", help="Actual wins minus expected wins")}))
        download_button(teams, f"{ctx.tag}_{ctx.league_id}_teams.csv", "Download team table", "overview_teams_export")

with st.expander("What is in this data"):
    st.write("Only games in this dataset are counted. A team or player may have played more.")
    st.write(f"Source: {ctx.location}. Batting rows: {len(ctx.batting):,}. Pitching rows: {len(ctx.pitching):,}.")
    st.write("New to this? The Analyst guide page explains which numbers to trust and how to read a player.")
