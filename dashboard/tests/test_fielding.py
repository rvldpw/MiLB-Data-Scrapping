import math
from pathlib import Path

import numpy as np
import pandas as pd
import pytest

from dashboard.fielding import lines, positions, rates, scout_fielder
from test_pitch import local_dataset


def rows(player, position, games, chances, errors=0, assists=0, steals=0, caught=0, passed=0, team=1):
    """One player's fielding lines: `games` games, the totals spread evenly."""
    each = lambda n: [n // games + (i < n % games) for i in range(games)]
    return pd.DataFrame({"game_pk": [player * 1000 + i for i in range(games)], "team_id": team, "player_id": player, "player_position": position,
                         "fielding_TC": each(chances), "fielding_E": each(errors), "fielding_A": each(assists), "fielding_PO": each(chances - assists - errors),
                         "fielding_SB": each(steals), "fielding_CS": each(caught), "fielding_PB": each(passed)})


def league(position, count=30, seed=0):
    rng = np.random.default_rng(seed)
    return pd.concat([rows(100 + i, position, 40, int(rng.integers(120, 260)), errors=int(rng.integers(4, 12)), assists=int(rng.integers(0, 12)),
                           steals=int(rng.integers(30, 60)), caught=int(rng.integers(2, 14))) for i in range(count)])


def test_rates_have_floors_and_the_right_denominators():
    t = lines(pd.concat([rows(1, "SS", 20, 100, errors=4), rows(2, "SS", 5, 30, errors=1), rows(3, "C", 30, 200, steals=30, caught=10)]))
    r = rates(t)
    assert r.loc[(1, "SS"), "E_100"] == pytest.approx(4.0) and r.loc[(1, "SS"), "TC_G"] == pytest.approx(5.0)
    assert math.isnan(r.loc[(2, "SS"), "E_100"]) and math.isnan(r.loc[(2, "SS"), "TC_G"])  # 30 chances in 5 games: below both floors
    assert r.loc[(3, "C"), "CS_pct"] == pytest.approx(.25) and math.isnan(r.loc[(1, "SS"), "CS_pct"])


def test_a_clean_busy_shortstop_with_no_arm_grade_at_short():
    everyone = pd.concat([league("SS"), rows(1, "SS", 40, 330, errors=2, assists=150)])
    measures, grades, notes, table, group = scout_fielder(everyone, 1)
    assert group == "SS" and grades["Field"] >= 65
    assert math.isnan(grades["Arm"]) and notes == {"Arm": "not graded at SS"}
    assert {"Errors per 100", "Chances a game"} <= set(measures["measure"]) and set(measures["tool"]) == {"Field"}
    assert table.loc["SS", "Chances"] == 330 and table.loc["SS", "Fld %"] == pytest.approx(328 / 330)


def test_a_catcher_is_graded_on_runners_thrown_out():
    everyone = pd.concat([league("C", seed=1), rows(1, "C", 40, 300, errors=3, steals=40, caught=25, passed=2)])
    measures, grades, notes, table, group = scout_fielder(everyone, 1)
    assert group == "C" and grades["Arm"] >= 65 and not notes.get("Arm")
    assert "Runners thrown out" in set(measures["measure"])
    assert table.loc["C", "Caught %"] == pytest.approx(25 / 65) and table.loc["C", "Passed balls"] == 2


def test_outfield_arm_is_assists_and_left_and_right_field_share_a_bar():
    everyone = pd.concat([league("LF", 15, seed=2), league("RF", 15, seed=3), rows(1, "RF", 40, 90, errors=1, assists=12)])
    _, grades, _, _, group = scout_fielder(everyone, 1)
    assert group == "Corner OF" and grades["Arm"] >= 65


def test_main_position_is_the_one_with_most_chances_and_thin_work_stays_ungraded():
    everyone = pd.concat([league("2B"), league("SS", seed=5), rows(1, "SS", 3, 15), rows(1, "2B", 30, 150, errors=3), rows(1, "DH", 5, 0).assign(game_pk=range(7000, 7005))])
    _, grades, notes, table, group = scout_fielder(everyone, 1)
    assert group == "2B" and list(table.index) == ["2B", "SS"]  # (a DH line, with no chances, is left out of the table) and notes["Arm"] == "not graded at 2B"
    _, grades, notes, _, group = scout_fielder(pd.concat([league("SS"), rows(1, "SS", 4, 20)]), 1)
    assert group == "SS" and math.isnan(grades["Field"]) and notes["Field"] == "not enough data"


def test_a_player_with_no_graded_position_gets_no_grades():
    everyone = pd.concat([league("SS"), rows(1, "DH", 10, 0), rows(2, "P", 10, 5)])
    measures, grades, notes, table, group = scout_fielder(everyone, 1)
    assert group is None and measures.empty and all(math.isnan(v) for v in grades.values()) and notes["Field"] == "no fielding"
    assert scout_fielder(everyone, 999)[4] is None


def test_scouting_tab_shows_field_and_arm_from_the_fielding_table(tmp_path, monkeypatch):
    from streamlit.testing.v1 import AppTest
    local_dataset(tmp_path)
    mine = rows(657675, "SS", 3, 21, errors=1, assists=9).assign(season=2021, game_date="2021-05-01", game_type="R", player_full_name="P",
                                                                 game_pk=[100, 101, 102])
    mine.to_parquet(tmp_path / "data/season-2021/league-126/team-1/fielding.parquet")
    monkeypatch.setenv("MILB_DATA_DIR", str(tmp_path))
    app = AppTest.from_file(str(Path(__file__).resolve().parents[1] / "Home.py"), default_timeout=90)
    app.session_state["data_source"] = "Local dataset"
    app.run().switch_page("pages/1_Player_Dashboard.py").run()
    assert not app.exception, [x.message for x in app.exception]
    text = " ".join(m.value for m in app.markdown)
    assert ">Field<" in text and ">Arm<" in text and "not graded at SS" in text and "not enough data" in text
    assert "Fielding" in text and any("Fld %" in d.value.columns for d in app.dataframe)
