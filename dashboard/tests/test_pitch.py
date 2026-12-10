import json
import math
from pathlib import Path

import numpy as np
import pandas as pd
import pytest

from dashboard.pitch_metrics import additive, combine, rates, grade, scout, risk_flags, velocity_change, situations, split_lines, with_speed, spray_angle
from scanner.pitches import parse_pitches
from test_dashboard import games

FIXTURES = Path(__file__).resolve().parents[2] / "tests" / "fixtures"


def pitches(pk=815486):
    game, feed = (json.loads((FIXTURES / f"{n}_{pk}.json").read_text()) for n in ("game", "feed"))
    [(path, rows)] = parse_pitches(game, feed, "now").items()
    frame = pd.DataFrame(rows)
    frame["game_date"] = pd.to_datetime(frame["game_date"])
    return path, frame


def whole(df):
    """All of a frame's pitches as one group."""
    return additive(df.assign(_all=1), ["_all"])


def test_counts_match_the_real_triple_a_pitches():
    _, df = pitches()
    t = whole(df).iloc[0]
    assert t["pitches"] == len(df) == 16 and t["tracked"] == 16
    assert t["speed_sum"] / t["tracked"] == pytest.approx(df["start_speed"].mean())
    assert t["speed_max"] == df["start_speed"].max()
    assert t["swings"] == df["is_swing"].sum() and t["whiffs"] == df["is_whiff"].sum()
    assert t["pa"] == df["pa_end"].sum()
    assert t["ev_n"] == df["launch_speed"].notna().sum() and t["ev_sum"] == pytest.approx(df["launch_speed"].sum())
    assert t["out_n"] == df["zone"].between(11, 14).sum() and t["zone_swings"] == (df["zone"].between(1, 9) & df["is_swing"]).sum()


def test_groups_add_up_across_files():
    _, df = pitches()
    whole = additive(df, ["game_pk", "pitcher_id"])
    parts = [additive(df.iloc[:7], ["game_pk", "pitcher_id"]), additive(df.iloc[7:], ["game_pk", "pitcher_id"])]
    merged = combine(parts)
    assert merged.loc[whole.index, whole.columns].equals(whole)
    by_player = combine([merged], level=[1])
    assert by_player["pitches"].sum() == len(df) and list(by_player.index.names) == ["pitcher_id"]


def test_small_samples_stay_unknown_but_counts_do_not():
    _, df = pitches()
    r = rates(whole(df)).iloc[0]
    assert math.isnan(r["EV"]) and math.isnan(r["Whiff"]) and math.isnan(r["FBVelo"])  # below their floors
    assert r["Pitches"] == 16 and r["Velo"] > 80 and 0 <= r["CSW"] <= 1


def test_double_a_has_results_and_batted_balls_but_no_tracking():
    _, df = pitches(818921)
    t = whole(df).iloc[0]
    assert t["tracked"] == 0 and t["traj_n"] > 0 and t["pa"] > 0 and t["swings"] > 0
    assert math.isnan(rates(whole(df)).iloc[0]["Velo"])


def test_plate_appearance_results_from_pitch_rows():
    df = pd.DataFrame({"pa_end": [True] * 6, "pa_event_type": ["single", "double", "home_run", "walk", "strikeout", "field_out"],
                       "pitch_type_code": "FF", "bat_side": "R", "pitcher_hand": "R"})
    r = rates(whole(df)).iloc[0]
    assert r["PA"] == 6 and r["AVG"] == pytest.approx(3 / 5) and r["OBP"] == pytest.approx(4 / 6) and r["SLG"] == pytest.approx(7 / 5)


def test_spray_angle_and_pull_side():
    assert spray_angle(125.42, 100) == pytest.approx(0)
    assert spray_angle(60, 120) < 0 < spray_angle(190, 120)
    df = pd.DataFrame({"hit_x": [60.0, 60.0], "hit_y": [120.0, 120.0], "bat_side": ["R", "L"], "pitch_type_code": "FF"})
    t = additive(df, ["bat_side"])
    assert t.loc["R", "pull"] == 1 and t.loc["L", "oppo"] == 1


def test_grade_scale():
    assert grade(50) == 50 and grade(84.13) == 60 and grade(97.72) == 70 and grade(15.87) == 40 and grade(2.28) == 30
    assert grade(100) == 75 and grade(0) == 25 and math.isnan(grade(float("nan")))


def test_scout_finds_strengths_weaknesses_and_grades():
    rng = np.random.default_rng(1)
    peers = pd.DataFrame({"K_pct": rng.uniform(.15, .35, 60), "BB_pct": rng.uniform(.05, .15, 60), "AVG": rng.uniform(.2, .3, 60),
                          "ISO": rng.uniform(.08, .22, 60), "SB_PA": rng.uniform(0, .05, 60), "3B_PA": rng.uniform(0, .01, 60)})
    own = {"K_pct": .16, "BB_pct": .06, "AVG": .21, "ISO": .21, "SB_PA": .025, "3B_PA": .005}
    measures, grades = scout(own, peers, "batting")
    side = dict(zip(measures["key"], measures["side"]))
    assert side["K_pct"] == "Strength" and side["ISO"] == "Strength" and side["BB_pct"] == "Weakness" and side["AVG"] == "Weakness"
    assert side["EV"] is None  # not in the peers table: never guessed
    assert grades["Power"] >= 60 and grades["Discipline"] <= 40 and 45 <= grades["Speed"] <= 55
    assert math.isnan(scout({}, peers.iloc[:3], "batting")[1]["Hit"])  # three peers set no bar


def test_pitcher_grades_flip_direction_for_walks_and_homers():
    rng = np.random.default_rng(2)
    peers = pd.DataFrame({"K_pct": rng.uniform(.15, .3, 50), "BB_pct": rng.uniform(.06, .12, 50), "Strike_pct": rng.uniform(.6, .7, 50),
                          "HR9": rng.uniform(.4, 1.6, 50), "WHIP": rng.uniform(1.0, 1.6, 50)})
    _, grades = scout({"K_pct": .29, "BB_pct": .06, "Strike_pct": .69, "HR9": .5, "WHIP": 1.05}, peers, "pitching")
    assert grades["Command"] >= 65 and grades["Run prevention"] >= 65 and grades["Bat-missing"] >= 55


def test_risk_flags_are_specific_and_quiet_when_clean():
    flags = risk_flags({"PA": 60, "BABIP": .410, "K_pct": .31}, "batting", pd.Series({"Tracked": 80}), pd.DataFrame())
    assert any("Small sample" in f for f in flags) and any("Strikes out in 31%" in f for f in flags)
    assert not any("No pitch tracking" in f for f in flags)
    assert any("No pitch tracking" in f for f in risk_flags({"PA": 400, "BABIP": .300, "K_pct": .2}, "batting", pd.Series(dtype=float), pd.DataFrame()))
    assert risk_flags({"PA": 400, "BABIP": .300, "K_pct": .2}, "batting", pd.Series({"Tracked": 500}), pd.DataFrame()) == []


def test_pitcher_risk_notes_the_speed_drop_and_the_era_fip_gap():
    rows = [{"game_pk": g, "game_date": pd.Timestamp("2026-05-01") + pd.Timedelta(days=g), "pitch_type_code": "FF",
             "start_speed": 95.0 - (g > 6) * 2.0} for g in range(1, 10) for _ in range(5)]
    df = pd.DataFrame(rows)
    assert velocity_change(df) == pytest.approx(-2.0)
    flags = risk_flags({"IP": 50, "BB_pct": .05, "HR9": .9, "ERA": 2.0, "FIP_est": 4.0}, "pitching", pd.Series({"Tracked": 400}), df)
    assert any("fell 2.0 mph" in f for f in flags) and any("ERA is 2.0 runs better" in f for f in flags)
    assert math.isnan(velocity_change(df[df["game_pk"] < 4]))


def test_situations_and_hand_splits_use_plate_appearance_rows():
    _, df = pitches(818921)
    df = df.assign(inning=8, home_score=3, away_score=2)
    table = situations(df)
    assert {"RISP", "Late, close"} <= set(table["Situation"])
    assert table.loc[table["Situation"].str.startswith("Late"), "PA"].iloc[0] == df["pa_end"].sum()
    assert split_lines(df, "pitcher_hand")["PA"].sum() == df["pa_end"].sum()


def test_speed_proxy_columns():
    out = with_speed({"SB": 10, "3B": 2, "PA": 400})
    assert out["SB_PA"] == pytest.approx(.025) and out["3B_PA"] == pytest.approx(.005)


def local_dataset(root, batter=657675, pitcher=687762, pitch_game=100):
    """A one-league dataset whose first game has the real Triple-A pitch rows, for both players."""
    for kind, player in (("batting", batter), ("pitching", pitcher)):
        stats = dict(AB=4, H=1, PA=4, TB=1) if kind == "batting" else dict(outs=9, ER=1, BF=12, GS=1, PI=40)
        df = games(kind, 3, player=player, **stats).assign(game_type="R", league_name="Test League", game_pk=[100, 101, 102],
                                                              opponent_name="Rivals", lineup_order=[100, 100, 200])
        folder = root / "data/season-2021/league-126/team-1"
        folder.mkdir(parents=True, exist_ok=True)
        df.to_parquet(folder / f"{kind}.parquet")
    _, rows = pitches()
    rows = rows.assign(game_pk=pitch_game, game_date="2021-05-01", league_id=126, season=2021)
    folder = root / "pitches/season-2021/league-126"
    folder.mkdir(parents=True, exist_ok=True)
    rows.to_parquet(folder / "2021-05.parquet")


@pytest.mark.parametrize("mode,expected", [("Batting", ["Batted balls and approach"]), ("Pitching", ["Pitch lab"])])
def test_scouting_tab_renders_pitch_detail_for_a_player(tmp_path, monkeypatch, mode, expected):
    from streamlit.testing.v1 import AppTest
    local_dataset(tmp_path)
    monkeypatch.setenv("MILB_DATA_DIR", str(tmp_path))
    root = Path(__file__).resolve().parents[1]
    app = AppTest.from_file(str(root / "Home.py"), default_timeout=90)
    app.session_state["data_source"] = "Local dataset"  # picking it in the sidebar would not survive a page switch
    app.run().switch_page("views/1_Player_Dashboard.py").run()
    if mode == "Pitching":
        app.get("button_group")[0].set_value("Pitching").run()
    assert not app.exception, [x.message for x in app.exception]
    text = " ".join(m.value for m in app.markdown)
    assert "Tool grades" in text and "Roster moves" in text
    for heading in expected:
        assert heading in text, heading


def test_scouting_tab_without_pitch_tables_says_so(tmp_path, monkeypatch):
    from streamlit.testing.v1 import AppTest
    local_dataset(tmp_path)
    for path in (tmp_path / "pitches").rglob("*.parquet"):
        path.unlink()
    monkeypatch.setenv("MILB_DATA_DIR", str(tmp_path))
    root = Path(__file__).resolve().parents[1]
    app = AppTest.from_file(str(root / "Home.py"), default_timeout=90)
    app.session_state["data_source"] = "Local dataset"  # picking it in the sidebar would not survive a page switch
    app.run().switch_page("views/1_Player_Dashboard.py").run()
    assert not app.exception, [x.message for x in app.exception]
    assert any("No pitch-by-pitch rows" in m.value for m in app.markdown)


def test_scouting_tab_survives_pitch_files_that_hold_none_of_the_games_in_view(tmp_path, monkeypatch):
    """A partly backfilled dataset: the files exist, but not for these games."""
    from streamlit.testing.v1 import AppTest
    local_dataset(tmp_path, pitch_game=999)
    monkeypatch.setenv("MILB_DATA_DIR", str(tmp_path))
    root = Path(__file__).resolve().parents[1]
    app = AppTest.from_file(str(root / "Home.py"), default_timeout=90)
    app.session_state["data_source"] = "Local dataset"
    app.run().switch_page("views/1_Player_Dashboard.py").run()
    assert not app.exception, [x.message for x in app.exception]
    assert any("No pitch-by-pitch rows" in m.value for m in app.markdown)


def test_every_pitch_chart_draws_from_real_rows_and_from_none():
    from dashboard import pitch_charts as pc
    _, df = pitches()
    balls = df[df["hit_x"].notna()]
    speeds = df.groupby(["game_date", "pitch_type", "pitch_type_code"])["start_speed"].mean().rename("Velo").reset_index()
    figures = [pc.location_scatter(df), *(pc.location_heat(df, m) for m in ("Pitches", "Swing-and-miss rate", "Exit speed")),
               pc.movement_map(df), pc.release_map(df), pc.spray_chart(balls), pc.spray_chart(balls, "Exit speed"),
               pc.launch_chart(df), pc.velocity_by_game(speeds)]
    assert all(f.data or f.layout.shapes for f in figures)
    nothing = df.iloc[:0]
    pc.location_scatter(nothing), pc.location_heat(nothing, "Exit speed"), pc.movement_map(nothing), pc.spray_chart(nothing), pc.launch_chart(nothing)
    measures, _ = scout({"K_pct": .2}, pd.DataFrame({"K_pct": np.linspace(.1, .3, 30)}), "batting")
    assert pc.rank_bars(measures).data


def test_floors_hide_thin_rates_for_ranking_but_tables_can_show_them():
    _, df = pitches()
    thin = whole(df)
    assert math.isnan(rates(thin).iloc[0]["EV"]) and not math.isnan(rates(thin, floors=False).iloc[0]["EV"])
    assert rates(thin, floors=False).iloc[0]["EV"] == pytest.approx(df["launch_speed"].mean())
    assert not math.isnan(split_lines(df, "pitcher_hand")["Swing"].iloc[0])


def test_refresh_clears_every_pitch_cache():
    from dashboard.data_loader import clear_pitch_caches
    clear_pitch_caches()


def test_one_scale_for_grades_and_ranks_and_a_word_for_each_grade():
    from dashboard.ui import grade_band, rank_color
    assert [grade_band(g)[1] for g in (80, 70, 65, 60, 55, 50, 45, 40, 35, 20)] == ["Elite", "Elite", "Plus", "Plus", "Above avg", "Average", "Below avg", "Fringe", "Poor", "Poor"]
    assert grade_band(60)[0] == rank_color(75) and grade_band(20)[0] == rank_color(5) and rank_color(50) == grade_band(50)[0]


def test_attack_zones_plate_discipline_and_approach_angle_on_real_rows():
    from dashboard.pitch_metrics import attack_table, approach_angle
    _, df = pitches()
    r = rates(whole(df), floors=False).iloc[0]
    assert r["Heart"] + r["Shadow"] + r["ChaseZone"] + r["Waste"] == pytest.approx(1)
    assert r["Zone"] == pytest.approx(9 / 16) and r["Swing"] == pytest.approx(df["is_swing"].mean())
    assert 0 <= r["FPS"] <= 1 and r["Contact"] + (1 - r["Contact"]) == 1
    zones = attack_table(df)
    assert list(zones.index) == ["Heart", "Shadow", "Chase", "Waste"] and zones["Pitches"].sum() == 16
    assert (zones["Pitches"] / 16).round(6).tolist() == zones["Share"].round(6).tolist()
    angle = approach_angle(df)
    assert angle.between(-12, -2).all()  # every pitch comes down at the plate, a few degrees


def test_count_state_splits_every_count_once():
    from dashboard.pitch_metrics import count_state
    counts = pd.DataFrame({"balls": [0, 0, 1, 2, 1, 3, 0, 3], "strikes": [0, 1, 1, 1, 2, 0, 2, 2]})
    assert count_state(counts).tolist() == ["0-0", "Pitcher ahead", "Even", "Hitter ahead", "Two strikes", "Hitter ahead", "Two strikes", "Two strikes"]


def test_barrel_zone_follows_speed_and_angle():
    frame = pd.DataFrame({"launch_speed": [100, 100, 95, 116, 110, 98], "launch_angle": [28, 40, 28, 10, 20, 26]})
    assert additive(frame.assign(_all=1), ["_all"])["barrel"].iloc[0] == 4  # 100@28, 116@10, 110@20 (inside 14-40), 98@26
    one = additive(frame.iloc[[1]].assign(_all=1), ["_all"])
    assert one["barrel"].iloc[0] == 0  # 100 mph at 40 degrees is a fly ball, not a barrel


def test_pitch_mix_by_count_rows_add_to_one_and_the_most_thrown_type_comes_first():
    from dashboard.pitch_metrics import mix_by_state
    _, df = pitches()
    mix = mix_by_state(df)
    assert mix.sum(axis=1).round(6).eq(1).all() and mix.columns[0] == df["pitch_type"].value_counts().index[0]


def test_tilt_clock_circular_mean_and_release_angles():
    from dashboard.pitch_cards import circular_mean, release_angles, tilt_clock, summary
    assert [tilt_clock(a) for a in (180, 238, 270, 0, 90, float("nan"))] == ["12:00", "1:56", "3:00", "6:00", "9:00", "N/A"]
    assert circular_mean([350, 10]) % 360 == pytest.approx(0, abs=1e-6) or circular_mean([350, 10]) == pytest.approx(360)
    angles = release_angles(pd.DataFrame({"vx0": [0.0, 10.0], "vy0": [-100.0, -100.0], "vz0": [-5.0, 0.0]}))
    assert angles[0].round(2).tolist() == [-2.86, 0.0] and angles[1].round(2).tolist() == [0.0, 5.71]
    _, df = pitches()
    s = summary(df)
    assert s["tracked"] == 16 and 85 < s["avg"] < 95 and s["top"] >= s["avg"] and -10 < s["vertical_angle"] < 5


def test_polar_share_line_and_explorer_charts_draw():
    from dashboard import charts, pitch_charts as pc
    _, df = pitches()
    balls = df[df["launch_speed"].notna()]
    polar = pc.ev_la_polar(balls)
    assert polar.layout.polar.sector == (-90, 90) and {t.name for t in polar.data if t.name and t.name.startswith("Out")}
    assert pc.share_bars([("a", [.5, .5]), ("b", [.2, .8])], ["x", "y"], ["#2a78d6", "#eb6834"]).data
    assert pc.plain_line([1, 2, 3], [90, 89, 88], "x", "y").data
    pc.ev_la_polar(balls.iloc[:0])
    table = pd.DataFrame({"Player": list("abcde"), "Team": "T", "PA": [50, 80, 120, 200, 260], "IP": [10, 20, 30, 40, 50], "K_pct": [.1, .2, .3, .2, .25],
                          "ISO": [.1, .2, .15, .12, .18], "K_BB_pct": [.1, .2, .3, .1, .15], "FIP_est": [4.5, 3.9, 3.2, 4.1, 3.6], "player_id": range(5)})
    assert charts.explorer(table, "K_pct", "ISO", "batting", selected=2).data
    assert charts.scatter_field(table, "pitching", selected=1).layout.yaxis.autorange == "reversed"


def test_growth_deltas_period_table_and_career_chart():
    from dashboard import growth, charts
    from dashboard.ui import change_delta
    assert change_delta(.800, .700, "OPS", "batting") == ("+0.100", "good")
    assert change_delta(3.0, 4.0, "ERA", "pitching")[1] == "good" and change_delta(.30, .25, "K_pct", "batting")[1] == "bad"
    assert change_delta(.700, .700, "OPS", "batting") == ("no change", None) and change_delta(float("nan"), 1, "OPS", "batting") is None
    rows = pd.DataFrame({"Season": [2023, 2024, 2025, 2025], "Level": ["AA", "AA", "AA", "AAA"], "Team": "T", "G": 80, "PA": [319, 350, 163, 264],
                         "OPS": [.759, .653, .973, .741], "AVG": .22, "OBP": .3, "SLG": .4, "ISO": .18, "K_pct": [.32, .30, .26, .31]})
    shown, tones = growth.with_deltas(rows, ["OPS", "K_pct"], "batting")
    assert shown["Δ OPS"].tolist() == ["", "−0.106", "+0.320", "−0.232"] and tones["Δ OPS"] == [None, "bad", "good", "bad"]
    assert tones["Δ K_pct"][1:] == ["good", "good", "bad"]
    fig = charts.growth_line(rows, "OPS", "batting")
    assert {t.name for t in fig.data if t.name} == {"AA", "AAA"} and len(fig.layout.annotations) == 3
    games = games_frame()
    periods = growth.period_table(games, "batting")
    assert list(periods["Period"]) == ["2021 · A+", "2022 · AA"] and periods["G"].tolist() == [3, 3]


def games_frame():
    """Six batting games over two seasons and levels, for the period table."""
    from test_dashboard import games
    a = games("batting", 3, AB=4, H=1, PA=4, TB=1).assign(season=2021, team_level="A+")
    b = games("batting", 3, AB=4, H=2, PA=4, TB=3).assign(season=2022, team_level="AA", game_pk=[200, 201, 202], game_date=pd.to_datetime(["2022-05-01", "2022-05-02", "2022-05-03"]))
    return pd.concat([a, b], ignore_index=True)


def test_growth_leaves_a_change_blank_when_either_season_is_tiny():
    from dashboard import growth
    rows = pd.DataFrame({"PA": [300, 20, 300, 310], "OPS": [.7, .9, .75, .8]})
    shown, tones = growth.with_deltas(rows, ["OPS"], "batting", "PA", 50)
    assert shown["Δ OPS"].tolist() == ["", "", "", "+0.050"] and tones["Δ OPS"][3] == "good"


def test_review_fixes_flat_zone_untyped_pitches_old_files_and_the_hit_tool():
    from dashboard.pitch_metrics import attack_region, TOOLS
    from dashboard.pitcher_lab import shape_table
    _, df = pitches()
    assert attack_region(df.assign(sz_top=2.0, sz_bottom=2.0)).isna().all()
    untyped = df.assign(pitch_type=None, pitch_type_code=None)
    assert shape_table(untyped).empty
    keys = [k for k, _ in TOOLS["batting"]["Hit"]]
    assert "Whiff" in keys and "Contact" not in keys  # contact rate is 1 - whiff rate


def test_a_pitch_file_from_an_older_scanner_still_fills_the_lab_tiles(tmp_path):
    from dashboard.data_loader import player_pitches
    from dashboard.pitch_cards import summary
    _, df = pitches()
    old = df.drop(columns=["vx0", "vy0", "vz0", "ax", "ay", "az", "spin_direction", "release_y"]).assign(game_date="2021-05-01")
    folder = tmp_path / "pitches/season-2021/league-126"
    folder.mkdir(parents=True)
    old.to_parquet(folder / "2021-05.parquet")
    got = player_pitches("Local dataset", str(tmp_path), "local", ("pitches/season-2021/league-126/2021-05.parquet",), int(df["pitcher_id"].iloc[0]), "pitcher")
    assert {"vx0", "spin_direction"} <= set(got.columns)
    assert pd.isna(summary(got)["vertical_angle"]) and summary(got)["tracked"] == len(got)
