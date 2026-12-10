"""Run from the repository root: streamlit run dashboard/Home.py."""
import sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

import streamlit as st
from dashboard.context import load_context
from dashboard.ui import inject_mobile_css, footer

st.set_page_config(page_title="Farmboard", page_icon=":material/sports_baseball:", layout="wide", initial_sidebar_state="auto")
inject_mobile_css()
# The folder must not be named `pages`: a cold server would then run a linked page directly, without this file.
page = st.navigation([
    st.Page("views/0_Overview.py", title="Overview", icon=":material/grid_view:", default=True),
    st.Page("views/1_Player_Dashboard.py", title="Player lab", icon=":material/person_search:"),
    st.Page("views/2_Team_Dashboard.py", title="Team room", icon=":material/groups:"),
    st.Page("views/3_Trade_Simulator.py", title="Roster scenarios", icon=":material/swap_horiz:"),
    st.Page("views/4_Metric_Guide.py", title="Analyst guide", icon=":material/school:"),
], position="top")
# st.switch_page (a player card opening the Player lab) drops the sidebar's widget state and the filters fall back to
# their defaults. Writing each value back makes it plain session state, which survives the switch.
for key in [k for k in st.session_state if str(k).startswith(("scope_", "dates_", "data_source", "dataset_repository", "local_dataset"))]:
    st.session_state[key] = st.session_state[key]
st.session_state["_context"] = load_context()
page.run()
footer()
