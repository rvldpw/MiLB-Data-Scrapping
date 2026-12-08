"""Farmboard visual language: iOS-style grouped cards on a light grey ground.

System font stack (San Francisco on Apple devices), large bold titles, white rounded cards with a hairline and a soft
shadow, pill controls, Apple blue as the one accent and orange as its opposite.
"""
from html import escape
import numpy as np
import pandas as pd
import streamlit as st

from dashboard.assets import player_photo_html, team_logo_html
from dashboard.glossary import METRICS, COUNT_NAMES, label, code, definition, keys_for, direction
from dashboard.metrics import innings_text

INK = "#1c1c1e"
MUTED = "#6e6e73"
ACCENT = "#007aff"     # Apple blue: the one accent
BAD = "#ff9500"        # orange: the opposite pole to blue
WARN = "#ffb000"
BLUE = "#5856d6"       # indigo
GOOD = "#34c759"
PAPER = "#f2f2f7"
CARD = "#ffffff"
LINE = "#e5e5ea"
GRID = "#efeff4"

CSS = """
<style>
@import url('https://fonts.googleapis.com/css2?family=Inter:wght@400;500;600;700&display=swap');
:root { --bg:#f2f2f7; --card:#ffffff; --ink:#1c1c1e; --muted:#6e6e73; --faint:#8e8e93; --line:rgba(60,60,67,.14); --fill:rgba(118,118,128,.12);
        --blue:#007aff; --blue-soft:#e5f1ff; --blue-ink:#0a5bd6; --green:#34c759; --green-soft:#e3f6e7; --green-ink:#1f7a38;
        --orange:#ff9500; --orange-soft:#fff0db; --orange-ink:#b25e00; --red-soft:#ffe7e5; --red-ink:#c4201a; --gold-soft:#fff6d6;
        --shadow:0 0 0 .5px rgba(0,0,0,.05), 0 2px 12px rgba(0,0,0,.05); --radius:18px;
        --sans:-apple-system,BlinkMacSystemFont,'SF Pro Text','SF Pro Display','Inter',system-ui,'Segoe UI',sans-serif; }
html, body, .stApp, .stApp :where(p,li,label,input,textarea,select,button,td,th,a,span,div,h1,h2,h3,h4):not([data-testid="stIconMaterial"]) { font-family:var(--sans); }
[data-testid="stIconMaterial"] { font-family:'Material Symbols Rounded'!important; }
.stApp { background:var(--bg); color:var(--ink); -webkit-font-smoothing:antialiased; }
h1,h2,h3,h4 { color:var(--ink)!important; letter-spacing:-.022em; }
p,li { line-height:1.55; }
[data-testid="stCaptionContainer"], .stCaption { color:var(--muted); }
.block-container { max-width:1320px; padding:5.2rem 2.2rem 3.5rem; }

/* top bar: frosted, like a navigation bar */
[data-testid="stHeader"] { background:rgba(242,242,247,.72); -webkit-backdrop-filter:saturate(180%) blur(22px); backdrop-filter:saturate(180%) blur(22px); border-bottom:.5px solid var(--line); }
[data-testid="stHeader"] a[data-testid="stTopNavLink"], [data-testid="stHeader"] nav a { border-radius:999px; font-weight:500; color:var(--ink); }
[data-testid="stHeader"] a[aria-current="page"], [data-testid="stHeader"] a[data-active="true"] { background:var(--blue-soft)!important; color:var(--blue-ink)!important; }
[data-testid="stHeader"] a:hover { background:var(--fill); }

/* sidebar: a light, translucent source list */
[data-testid="stSidebar"] { background:rgba(250,250,252,.92); -webkit-backdrop-filter:blur(24px); backdrop-filter:blur(24px); border-right:.5px solid var(--line); }
[data-testid="stSidebar"] h3 { font-size:1.35rem!important; font-weight:700!important; margin-bottom:.1rem; }
[data-testid="stSidebar"] [data-testid="stExpander"] { background:var(--card); }
[data-testid="stSidebar"] [data-testid="stSidebarNavLink"][aria-current="page"] { background:var(--blue-soft); }

/* controls */
[data-baseweb="select"] > div, [data-baseweb="input"], [data-baseweb="base-input"], [data-baseweb="textarea"] { border-radius:12px!important; border-color:var(--line)!important; background:var(--card)!important; }
[data-testid="stDownloadButton"] button, .stButton button { border-radius:12px; font-weight:600; border:0; background:var(--fill); color:var(--blue-ink); box-shadow:none; transition:background .15s; }
[data-testid="stDownloadButton"] button:hover, .stButton button:hover { background:rgba(118,118,128,.2); color:var(--blue-ink); }
.stButton button[kind="primary"] { background:var(--blue); color:#fff; }
button:focus-visible, a:focus-visible, input:focus-visible, [role="tab"]:focus-visible { outline:3px solid rgba(0,122,255,.45)!important; outline-offset:2px; }
/* dropdown lists: a white sheet floating over the page, each choice a rounded row. Rows keep their 40px: the list is virtual */
[data-baseweb="popover"] > div:has([data-testid^="stSelectboxVirtualDropdown"]) { background:rgba(255,255,255,.94)!important; -webkit-backdrop-filter:saturate(180%) blur(22px); backdrop-filter:saturate(180%) blur(22px);
  border-radius:14px!important; padding:6px; margin:4px 0; box-shadow:0 0 0 .5px rgba(0,0,0,.1), 0 14px 38px rgba(0,0,0,.18)!important; }
[data-baseweb="popover"] > div:has([data-testid^="stSelectboxVirtualDropdown"]) > div, [data-baseweb="popover"] [data-testid^="stSelectboxVirtualDropdown"] { background:transparent!important; border-radius:0!important; }
[data-testid^="stSelectboxVirtualDropdown"], [data-testid^="stSelectboxVirtualDropdown"] * { font-family:var(--sans)!important; }
[data-testid="stSelectboxVirtualDropdown"] li { display:flex; align-items:center; border-radius:9px; padding:0 .7rem; font-size:.92rem; color:var(--ink); border-block:1px solid transparent; background-clip:padding-box; transition:background-color .12s; }
[data-testid="stSelectboxVirtualDropdown"] li > div { flex:1; min-width:0; }
/* aria-selected follows the pointer and the arrow keys, not the chosen value, so it is the highlight */
[data-testid="stSelectboxVirtualDropdown"] li:hover, [data-testid="stSelectboxVirtualDropdown"] li[aria-selected="true"] { background-color:var(--blue-soft); color:var(--blue-ink); }
/* Streamlit after 1.51 (react-aria markup, marked data-rac; requirements.txt pins 1.68): the select box, the tab underline, the chosen segment.
   The rules above this block are the same looks for the BaseWeb markup of 1.51 and earlier. */
[data-testid="stSelectbox"] [role="group"][data-rac], [data-testid="stMultiSelect"] [role="group"][data-rac] { border-radius:12px!important; border-color:var(--line)!important; background-color:var(--card)!important; }
[data-testid="stTab"] > div[data-rac] { display:none; }
[data-testid="stMultiSelectTagsContainer"] [data-tag] { border-radius:8px!important; background:var(--blue-soft)!important; color:var(--blue-ink)!important; font-weight:500; }
[data-testid="stMultiSelectTagsContainer"] [data-tag] button { color:var(--blue-ink)!important; }
[data-testid="stButtonGroup"] button[data-rac][data-selected] { color:var(--ink)!important; }
/* there the list itself is the floating box, with no popover around it */
[data-testid="stSelectboxVirtualDropdown"][data-rac] { background:#fff!important; border:0!important; border-radius:14px!important; padding:6px; box-shadow:0 0 0 .5px rgba(0,0,0,.1), 0 14px 38px rgba(0,0,0,.18)!important; }
[data-testid="stSelectboxVirtualDropdown"][data-rac] [role="option"] { padding:0; font-size:.92rem; color:var(--ink); }
[data-testid="stSelectboxVirtualDropdown"][data-rac] [role="option"] > div { border-radius:9px; padding:0 .7rem; }
[data-testid="stSelectboxVirtualDropdown"][data-rac] [role="option"]:is([data-hovered],[data-focused]) > div { background-color:var(--blue-soft)!important; color:var(--blue-ink); }
[data-testid="stSelectboxVirtualDropdown"][data-rac] [role="option"][data-selected] { font-weight:600; }
/* a box you type a name into carries a search glass */
[class*="st-key-player_pick_"] :is([data-baseweb="select"] > div, [role="group"][data-rac]), [class*="st-key-compare_pick_"] :is([data-baseweb="select"] > div, [role="group"][data-rac]), [class*="st-key-overview_find_"] input, .st-key-team_roster_search input {
  background-image:url("data:image/svg+xml,%3Csvg xmlns='http://www.w3.org/2000/svg' viewBox='0 0 20 20' fill='none' stroke='%238e8e93' stroke-width='2' stroke-linecap='round'%3E%3Ccircle cx='8.5' cy='8.5' r='5.5'/%3E%3Cpath d='M13 13l4 4'/%3E%3C/svg%3E")!important;
  background-repeat:no-repeat!important; background-position:.75rem 50%!important; background-size:1rem!important; padding-left:1.6rem!important; }
[class*="st-key-overview_find_"] input, .st-key-team_roster_search input { padding-left:2.3rem!important; }
[data-baseweb="tag"] { border-radius:8px!important; background:var(--blue-soft)!important; color:var(--blue-ink)!important; font-weight:500; }
[data-baseweb="tag"] [role="presentation"] svg { fill:var(--blue-ink); }
/* pills and segmented controls: the label above, the choices in one grey strip */
[data-testid="stButtonGroup"] { display:flex; flex-direction:column; align-items:flex-start; gap:.3rem; max-width:100%; }
[data-testid="stButtonGroup"] > div { background:var(--fill); border-radius:12px; padding:2px; gap:2px; max-width:100%; }
[data-testid="stButtonGroup"] label { white-space:nowrap; }
[data-testid="stButtonGroup"] button { border:0!important; border-radius:10px!important; background:transparent!important; font-weight:500; color:var(--ink); min-height:2rem; }
[data-testid="stButtonGroup"] button[aria-checked="true"], [data-testid="stButtonGroup"] button[aria-pressed="true"], [data-testid="stButtonGroup"] button[kind$="Active"] { background:#fff!important; box-shadow:0 1px 3px rgba(0,0,0,.14), 0 0 0 .5px rgba(0,0,0,.04); font-weight:600; }

/* tabs: one segmented pill, the open tab lifted */
[data-testid="stTabs"] [role="tablist"] { background:var(--fill); border-radius:12px; padding:3px; gap:2px; border:0; width:fit-content; max-width:100%; overflow-x:auto; }
[data-testid="stTabs"] [role="tab"] { border-radius:9px; padding:.4rem .95rem; margin:0; font-weight:500; color:var(--ink); white-space:nowrap; }
[data-testid="stTabs"] [role="tab"][aria-selected="true"] { background:#fff; box-shadow:0 1px 3px rgba(0,0,0,.14), 0 0 0 .5px rgba(0,0,0,.04); font-weight:600; color:var(--ink); }
[data-testid="stTabs"] [data-baseweb="tab-highlight"], [data-testid="stTabs"] [data-baseweb="tab-border"] { display:none; }

/* containers */
[data-testid="stDataFrame"] { border:0; border-radius:14px; overflow:hidden; box-shadow:var(--shadow); background:var(--card); }
[data-testid="stExpander"] { border:0!important; border-radius:14px!important; background:var(--card); box-shadow:var(--shadow); }
[data-testid="stVerticalBlockBorderWrapper"] > div { border-color:var(--line)!important; border-radius:14px!important; }
[data-testid="stAlert"] > div { background:var(--card)!important; color:var(--ink)!important; border:0; border-radius:14px; box-shadow:var(--shadow); }
[data-testid="stPlotlyChart"] { background:var(--card); border-radius:var(--radius); box-shadow:var(--shadow); padding:.5rem .4rem .2rem; overflow:hidden; }

/* titles */
.pagehead { padding:.2rem 0 .6rem; margin-bottom:.6rem; }
.pagehead h1 { font-size:2.4rem!important; font-weight:700!important; letter-spacing:-.03em!important; line-height:1.08!important; margin:0 0 .3rem!important; padding:0!important; }
.pagehead p { margin:0; color:var(--muted); font-size:1.05rem; max-width:720px; }
.section-title { margin:1.7rem 0 .75rem; }
.section-title h2 { font-size:1.4rem!important; font-weight:700!important; letter-spacing:-.02em!important; margin:0 0 .12rem!important; padding:0!important; }
.section-title p { margin:0; color:var(--muted); font-size:.9rem; }

/* scope bar: a quiet strip of what is selected */
.scope { display:flex; flex-wrap:wrap; margin:.1rem 0 1.1rem; border-radius:14px; background:var(--card); overflow:hidden; box-shadow:var(--shadow); }
.scope > div { padding:.55rem 1rem; border-right:.5px solid var(--line); min-width:0; }
.scope > div:last-child { border-right:0; }
.scope small, .fact small, .key-facts small, .grade small { display:block; color:var(--muted); font-size:.74rem; font-weight:500; letter-spacing:0; text-transform:none; white-space:nowrap; overflow:hidden; text-overflow:ellipsis; }
.scope b { font-weight:600; font-size:.9rem; font-variant-numeric:tabular-nums; white-space:nowrap; }

/* widgets */
.metric-strip { display:grid; grid-template-columns:repeat(var(--n,4),minmax(0,1fr)); gap:.75rem; margin:.25rem 0 1.1rem; }
.metric-cell { min-width:0; padding:1rem 1.15rem 1rem; display:flex; flex-direction:column; gap:.15rem; background:var(--card); border-radius:var(--radius); box-shadow:var(--shadow); }
.metric-name { color:var(--muted); font-size:.82rem; font-weight:500; white-space:nowrap; overflow:hidden; text-overflow:ellipsis; }
.metric-value { font-variant-numeric:tabular-nums; font-size:clamp(1.6rem,1.2rem + 1vw,2.15rem); font-weight:700; letter-spacing:-.035em; line-height:1.12; color:var(--ink); overflow-wrap:anywhere; }
.metric-value.txt { font-size:1.1rem; font-weight:600; letter-spacing:-.01em; line-height:1.35; }
.metric-note { color:var(--faint); font-size:.78rem; line-height:1.4; white-space:nowrap; overflow:hidden; text-overflow:ellipsis; }
.delta { display:inline-flex; align-items:center; gap:.25rem; font-size:.74rem; font-weight:600; border-radius:999px; padding:.12rem .55rem; background:var(--fill); color:var(--muted); width:fit-content; font-variant-numeric:tabular-nums; }
.delta.good { background:var(--green-soft); color:var(--green-ink); }
.delta.bad { background:var(--orange-soft); color:var(--orange-ink); }
.note { background:var(--card); border-radius:var(--radius); padding:1rem 1.2rem; margin:.3rem 0 .8rem; box-shadow:var(--shadow); }
.note h4 { margin:0 0 .3rem!important; font-size:1.02rem!important; font-weight:600!important; }
.note p { margin:0; font-size:.9rem; line-height:1.6; color:#3a3a3c; }
.note-grid { display:grid; grid-template-columns:repeat(var(--n,2),minmax(0,1fr)); gap:.75rem; margin:.3rem 0 1.1rem; align-items:stretch; }
.note-grid .note { margin:0; height:100%; }
.steps { counter-reset:step; display:grid; gap:.6rem; margin:.4rem 0 1.1rem; }
.step { position:relative; background:var(--card); border-radius:var(--radius); padding:.9rem 1.1rem .9rem 3.3rem; box-shadow:var(--shadow); }
.step::before { counter-increment:step; content:counter(step); position:absolute; left:1rem; top:.9rem; width:1.55rem; height:1.55rem; border-radius:50%; background:var(--blue); color:#fff; font-size:.8rem; font-weight:700; display:grid; place-items:center; }
.step b { display:block; font-size:.97rem; margin-bottom:.15rem; }
.step span { color:var(--muted); font-size:.88rem; line-height:1.55; }
.coverage { display:flex; gap:.6rem; align-items:baseline; padding:.65rem .95rem; background:var(--gold-soft); color:#7a5a00; border-radius:12px; font-size:.84rem; margin:0 0 1rem; }
.coverage b { font-weight:600; white-space:nowrap; }
.identity { display:flex; align-items:flex-start; gap:1.3rem; margin:.5rem 0 1.1rem; }
.identity > div:last-child { flex:1; min-width:0; }
.identity .facts { display:grid; grid-template-columns:repeat(auto-fit,minmax(215px,1fr)); gap:.7rem 0; }
.identity .facts .fact { padding:0 1rem 0 0; border-left:0; }
.identity .facts .fact span { white-space:nowrap; overflow:hidden; text-overflow:ellipsis; }
.identity-photo { flex-shrink:0; line-height:0; }
.identity-photo img { border-radius:22px!important; box-shadow:var(--shadow); }
.identity h1 { font-size:2.3rem!important; font-weight:700!important; letter-spacing:-.03em!important; margin:0 0 .55rem!important; line-height:1.08!important; padding:0!important; }
.facts { display:flex; flex-wrap:wrap; gap:.6rem 0; }
.facts.card { display:grid; grid-template-columns:repeat(auto-fit,minmax(120px,1fr)); background:var(--card); border-radius:var(--radius); padding:.9rem 0; margin:.25rem 0 1.1rem; box-shadow:var(--shadow); row-gap:.95rem; }
.facts.card .fact { padding:0 1.15rem; border-left:.5px solid var(--line); }
.facts.card .fact:first-child { padding-left:1.15rem; border-left:0; }
.fact { padding:0 1.15rem; border-left:.5px solid var(--line); min-width:0; }
.fact:first-child { padding-left:0; border-left:0; }
.fact small { margin-bottom:.12rem; }
.fact span { font-size:.96rem; font-weight:600; display:block; }
.fact .sub { display:block; color:var(--muted); font-size:.78rem; font-weight:400; margin-top:.1rem; }
.lvl, .fact .lvl { display:inline-block; border-radius:999px; padding:.14rem .65rem; font-size:.78rem; font-weight:600; white-space:nowrap; }
.subtle { color:var(--muted); font-size:.84rem; }
.footer { margin-top:2.5rem; padding-top:.9rem; border-top:.5px solid var(--line); color:var(--muted); font-size:.78rem; }
.club-grid { display:grid; grid-template-columns:repeat(auto-fill,minmax(205px,1fr)); gap:.75rem; margin:.3rem 0 1.1rem; }
.club { background:var(--card); border-radius:var(--radius); padding:.8rem .95rem .6rem; min-width:0; box-shadow:var(--shadow); }
.club-head { display:flex; align-items:center; gap:.5rem; min-width:0; }
.club-head b { font-size:.84rem; font-weight:600; white-space:nowrap; overflow:hidden; text-overflow:ellipsis; }
.club-line { display:flex; align-items:center; justify-content:space-between; gap:.5rem; margin:.35rem 0 .3rem; }
.club-record { font-size:1.3rem; font-weight:700; font-variant-numeric:tabular-nums; letter-spacing:-.03em; }
.spark { display:block; width:100%; height:34px; }
.key-facts { display:grid; grid-template-columns:repeat(auto-fit,minmax(130px,1fr)); background:var(--card); border-radius:var(--radius); margin:.25rem 0 1.1rem; overflow:hidden; box-shadow:var(--shadow); }
.key-facts > div { padding:.7rem 1rem; border-right:.5px solid var(--line); border-bottom:.5px solid var(--line); margin:0 -.5px -.5px 0; min-width:0; }
.key-facts small { margin-bottom:.1rem; }
.key-facts b { font-size:1.08rem; font-weight:600; font-variant-numeric:tabular-nums; white-space:nowrap; }

/* scouting card */
.grades { display:grid; grid-template-columns:repeat(auto-fit,minmax(150px,1fr)); gap:.75rem; margin:.3rem 0 1.1rem; }
.grade { background:var(--card); border-radius:var(--radius); padding:.95rem 1.1rem 1rem; min-width:0; box-shadow:var(--shadow); }
.grade small { font-size:.8rem; }
.grade .num { margin:.3rem 0 .65rem; white-space:nowrap; }
.grade .num b { display:block; font-size:2.3rem; font-weight:700; letter-spacing:-.04em; line-height:1; }
.grade .num span { display:block; margin-top:.28rem; color:var(--muted); font-size:.82rem; font-weight:500; overflow:hidden; text-overflow:ellipsis; }
.gauge { position:relative; height:6px; border-radius:3px; background:var(--fill); }
.gauge i { position:absolute; left:0; top:0; bottom:0; border-radius:3px; }
.gauge u { position:absolute; left:50%; top:-3px; bottom:-3px; width:1px; background:var(--faint); opacity:.6; }
.grade.na b { color:#c7c7cc; }
.traits { display:grid; grid-template-columns:repeat(2,minmax(0,1fr)); gap:.75rem; margin:.3rem 0 1.1rem; }
.trait { background:var(--card); border-radius:var(--radius); padding:.9rem 1.1rem .5rem; min-width:0; box-shadow:var(--shadow); }
.trait h4 { margin:0 0 .35rem!important; font-size:1.02rem!important; font-weight:700!important; display:flex; align-items:center; gap:.5rem; }
.trait h4::before { content:''; width:.6rem; height:.6rem; border-radius:50%; background:var(--rule,var(--faint)); }
.trait .row { display:grid; grid-template-columns:minmax(0,1fr) auto auto; gap:.8rem; align-items:baseline; padding:.45rem 0; border-top:.5px solid var(--line); font-size:.9rem; }
.trait .row span { white-space:nowrap; overflow:hidden; text-overflow:ellipsis; }
.trait .row b { font-weight:600; font-variant-numeric:tabular-nums; }
.trait .row em { font-style:normal; font-size:.74rem; font-weight:600; border-radius:999px; padding:.1rem .5rem; background:var(--fill); color:var(--muted); white-space:nowrap; }
.trait.good { --rule:var(--blue); } .trait.good .row em { background:var(--blue-soft); color:var(--blue-ink); }
.trait.bad { --rule:var(--orange); } .trait.bad .row em { background:var(--orange-soft); color:var(--orange-ink); }
.trait .none { color:var(--muted); font-size:.86rem; padding:.5rem 0 .55rem; border-top:.5px solid var(--line); }
.flags { margin:.2rem 0 1.1rem; display:grid; gap:.5rem; }
.flag { position:relative; background:var(--card); border-radius:14px; padding:.6rem 1rem .6rem 2.1rem; font-size:.9rem; line-height:1.45; box-shadow:var(--shadow); }
.flag::before { content:''; position:absolute; left:.95rem; top:1.05rem; width:.55rem; height:.55rem; border-radius:50%; background:var(--orange); }
.flag.clear::before { background:var(--green); }


/* pitcher summary tiles */
.pitchhero { display:grid; grid-template-columns:1.1fr 1.1fr 1.1fr 1.3fr; gap:.75rem; margin:.3rem 0 1rem; }
.ph { background:var(--card); border-radius:var(--radius); padding:.95rem 1.1rem 1rem; min-width:0; box-shadow:var(--shadow); display:flex; flex-direction:column; gap:.5rem; }
.ph > small { color:var(--muted); font-size:.8rem; font-weight:500; white-space:nowrap; overflow:hidden; text-overflow:ellipsis; }
.ph .big { display:flex; align-items:baseline; gap:.35rem; white-space:nowrap; }
.ph .big b { font-size:clamp(2.1rem,1.5rem + 1.6vw,3.2rem); font-weight:700; letter-spacing:-.045em; line-height:1; font-variant-numeric:tabular-nums; }
.ph .big i { font-style:normal; color:var(--muted); font-size:.95rem; font-weight:500; }
.ph .sub { color:var(--muted); font-size:.78rem; display:block; white-space:nowrap; overflow:hidden; text-overflow:ellipsis; }
.ph .duo { display:grid; grid-template-columns:repeat(3,1fr); gap:.4rem; margin-top:auto; font-size:1.05rem; font-weight:600; font-variant-numeric:tabular-nums; }
.ph .duo small { display:block; color:var(--muted); font-size:.72rem; font-weight:500; }
.ph .spinrow { display:flex; align-items:center; gap:.9rem; min-width:0; }
.ph .spinrow svg { flex:0 0 auto; width:66px; height:66px; }
.ph .pair { display:grid; gap:.35rem; min-width:0; }
.ph .pair b, .ph .quad b { display:block; font-size:1.45rem; font-weight:700; letter-spacing:-.03em; line-height:1.1; font-variant-numeric:tabular-nums; white-space:nowrap; }
.ph .quad { display:grid; grid-template-columns:repeat(3,minmax(0,1fr)); gap:.55rem .6rem; }
.ph .quad b { font-size:1.15rem; }
@media(max-width:1100px){ .pitchhero{grid-template-columns:repeat(2,minmax(0,1fr));} }
@media(max-width:600px){ .pitchhero{grid-template-columns:1fr;} .ph .quad{grid-template-columns:repeat(3,minmax(0,1fr));} }

.legend { display:flex; flex-wrap:wrap; gap:.4rem 1rem; margin:.2rem 0 .8rem; font-size:.82rem; color:var(--ink); }
.legend span { display:inline-flex; align-items:center; gap:.4rem; white-space:nowrap; }
.legend i { width:.7rem; height:.7rem; border-radius:50%; display:inline-block; }

/* activity rings */
.rings { display:grid; grid-template-columns:repeat(var(--n,3),minmax(0,1fr)); gap:.75rem; margin:.3rem 0 1.1rem; }
.ring { display:flex; align-items:center; gap:1rem; background:var(--card); border-radius:var(--radius); padding:.9rem 1.1rem; box-shadow:var(--shadow); min-width:0; }
.ring svg { flex:0 0 auto; width:64px; height:64px; }
.ring div { min-width:0; }
.ring small { display:block; color:var(--muted); font-size:.8rem; font-weight:500; white-space:nowrap; overflow:hidden; text-overflow:ellipsis; }
.ring b { display:block; font-size:1.55rem; font-weight:700; letter-spacing:-.03em; font-variant-numeric:tabular-nums; line-height:1.15; white-space:nowrap; }
.ring span { color:var(--faint); font-size:.76rem; white-space:nowrap; overflow:hidden; text-overflow:ellipsis; display:block; }

/* headline cards: icon tile and rank bar */
.metric-head { display:flex; align-items:center; gap:.5rem; min-width:0; }
.metric-ico { flex:0 0 auto; width:1.75rem; height:1.75rem; border-radius:9px; background:var(--blue-soft); color:var(--blue-ink); display:grid; place-items:center; }
.metric-ico svg { width:1.05rem; height:1.05rem; }
.rankbar { height:6px; border-radius:3px; background:var(--fill); overflow:hidden; margin-top:.35rem; }
.rankbar i { display:block; height:100%; border-radius:3px; }

/* player card: the whole card is the button that opens the player */
[class*="st-key-pcard_"] { position:relative; background:var(--card); border-radius:var(--radius); box-shadow:var(--shadow); padding:.85rem 1rem .9rem; gap:0!important; transition:transform .15s, box-shadow .15s; }
[class*="st-key-pcard_"]:hover, [class*="st-key-pcard_"]:focus-within { transform:translateY(-2px); box-shadow:0 0 0 .5px rgba(0,0,0,.06), 0 10px 26px rgba(0,0,0,.11); }
[class*="st-key-pcard_"] [data-testid="stElementContainer"]:has(.stButton) { position:absolute; inset:0; margin:0; width:auto; }
[class*="st-key-pcard_"] .stButton, [class*="st-key-pcard_"] .stButton button { width:100%; height:100%; }
[class*="st-key-pcard_"] .stButton button, [class*="st-key-pcard_"] .stButton button:hover { background:transparent!important; border-radius:var(--radius); }
[class*="st-key-pcard_"] .stButton button * { color:transparent!important; }
[class*="st-key-pcard_"] [data-testid="stMarkdownContainer"] { margin-bottom:0; }
.pc-top { display:flex; align-items:center; justify-content:space-between; gap:.5rem; min-height:1.5rem; margin-bottom:.45rem; }
.pc-rank { min-width:1.5rem; height:1.5rem; padding:0 .4rem; border-radius:999px; background:var(--fill); color:var(--muted); font-size:.76rem; font-weight:700; display:inline-grid; place-items:center; font-variant-numeric:tabular-nums; }
.pc-rank.r1 { background:#ffe9a8; color:#7a5a00; } .pc-rank.r2 { background:#e5e5ea; color:#3a3a3c; } .pc-rank.r3 { background:#f6d9c2; color:#8a4b12; }
.pc-who { display:flex; align-items:center; gap:.7rem; min-width:0; }
.pc-who img { flex:0 0 auto; }
.pc-who > div { min-width:0; }
.pc-who b { display:block; font-size:1.02rem; font-weight:700; letter-spacing:-.015em; white-space:nowrap; overflow:hidden; text-overflow:ellipsis; }
.pc-who span { display:flex; align-items:center; gap:.3rem; color:var(--muted); font-size:.8rem; white-space:nowrap; overflow:hidden; text-overflow:ellipsis; }
.pc-who span i { font-style:normal; overflow:hidden; text-overflow:ellipsis; }
.pc-main { display:grid; grid-template-columns:auto minmax(0,1fr); align-items:end; gap:.9rem; margin:.7rem 0 .6rem; }
.pc-main small, .pc-stats small { display:block; color:var(--muted); font-size:.72rem; font-weight:500; white-space:nowrap; }
.pc-main b { display:block; font-size:1.85rem; font-weight:700; letter-spacing:-.04em; line-height:1.05; font-variant-numeric:tabular-nums; white-space:nowrap; }
.pc-main .spark { height:38px; }
.pc-stats { display:grid; grid-template-columns:repeat(3,minmax(0,1fr)); gap:.6rem; border-top:.5px solid var(--line); padding-top:.6rem; }
.pc-stats b { display:block; font-size:.98rem; font-weight:600; font-variant-numeric:tabular-nums; white-space:nowrap; }
.pc-stats .rankbar { height:4px; margin-top:.3rem; }

/* player header */
.phero { position:relative; background:var(--card); border-radius:22px; box-shadow:var(--shadow); overflow:hidden; margin:.2rem 0 1rem; }
.phero-band { height:76px; background:linear-gradient(120deg,#dcecff 0%,#eef0ff 55%,#fff3e0 100%); }
.phero-body { display:flex; align-items:flex-start; gap:1.1rem; padding:0 1.4rem; margin-top:-38px; }
.phero-photo { flex:0 0 auto; line-height:0; border-radius:26px; background:var(--card); padding:4px; box-shadow:var(--shadow); }
.phero-main { min-width:0; flex:1; padding-top:48px; }
.phero-main h1 { font-size:2.2rem!important; font-weight:700!important; letter-spacing:-.03em!important; line-height:1.1!important; margin:0 0 .3rem!important; padding:0!important; }
.phero-line { display:flex; align-items:center; flex-wrap:wrap; gap:.3rem .55rem; color:var(--muted); font-size:.92rem; }
.phero-line b { color:var(--ink); font-weight:600; }
.phero-line .dot::before { content:'·'; margin-right:.55rem; color:var(--faint); }
.phero-now { display:flex; align-items:center; flex-wrap:wrap; gap:.35rem .6rem; margin-top:.5rem; font-size:.86rem; color:var(--muted); }
.phero-bio { display:grid; grid-template-columns:repeat(auto-fit,minmax(118px,1fr)); margin-top:1rem; border-top:.5px solid var(--line); }
.phero-bio > div { padding:.7rem 1.4rem .8rem; border-right:.5px solid var(--line); min-width:0; }
.phero-bio > div:last-child { border-right:0; }
.phero-bio small { display:block; color:var(--muted); font-size:.74rem; font-weight:500; white-space:nowrap; }
.phero-bio b { display:block; font-size:.98rem; font-weight:600; white-space:nowrap; overflow:hidden; text-overflow:ellipsis; }
.phero-bio span { display:block; color:var(--faint); font-size:.76rem; white-space:nowrap; }

@media(max-width:600px){ .phero-band{height:56px;} .phero-body{padding:0 1rem; gap:.8rem; margin-top:-30px;} .phero-photo img{width:72px!important; height:72px!important;}
  .phero-main{padding-top:38px;} .phero-main h1{font-size:1.5rem!important;} .phero-line{font-size:.84rem;} .phero-line .dot:last-child{flex-basis:100%;} .phero-line .dot:last-child::before{content:none;} .phero-bio{grid-template-columns:repeat(2,minmax(0,1fr));}
  .phero-bio > div{padding:.6rem 1rem; border-bottom:.5px solid var(--line);} .phero-bio > div:nth-child(2n){border-right:0;}
  [data-testid="stTabs"] [role="tablist"]{width:100%; scrollbar-width:none;} [data-testid="stTabs"] [role="tab"]{padding:.4rem .75rem;} }

/* phone: a choice strip scrolls sideways instead of wrapping, and a spacer column takes no room */
@media(max-width:640px){ [data-testid="stButtonGroup"] > div{flex-wrap:nowrap!important; overflow-x:auto; scrollbar-width:none;} [data-testid="stButtonGroup"] button{flex:0 0 auto;}
  [data-testid="stColumn"]:not(:has([data-testid="stElementContainer"])){display:none;} }
@media(max-width:900px){ .block-container{padding:4.5rem 1rem 3rem;} .metric-strip{grid-template-columns:repeat(2,minmax(0,1fr));} .metric-cell{padding:.8rem .95rem;} .metric-cell:last-child:nth-child(odd){grid-column:1/-1;} .scope > div{flex:1 1 40%; border-bottom:.5px solid var(--line);} .scope > div:nth-child(n+3){flex-basis:100%;} .rings{grid-template-columns:1fr;} }
@media(max-width:700px){ .traits{grid-template-columns:1fr;} .grades{grid-template-columns:repeat(2,minmax(0,1fr));} }
@media(max-width:600px){ .pagehead h1,.identity h1{font-size:1.85rem!important;} .metric-value{font-size:1.55rem;} .identity{align-items:flex-start;gap:.75rem;} .fact{padding:0 .8rem 0 0;border-left:0;flex:1 1 45%;}
  .key-facts{grid-template-columns:repeat(2,minmax(0,1fr));} .facts.card{grid-template-columns:repeat(2,minmax(0,1fr));} .facts.card .fact{border-left:0;}
  .identity{display:grid; grid-template-columns:auto minmax(0,1fr); align-items:center; gap:.7rem .8rem;} .identity > div:last-child{display:contents;}
  .identity h1{margin:0!important;} .identity-photo img{width:56px!important; height:56px!important;}
  .identity .facts{grid-column:1 / -1; grid-template-columns:1fr; gap:0; border-top:.5px solid var(--line);}
  .identity .facts .fact{display:flex; justify-content:space-between; align-items:baseline; gap:.9rem; padding:.45rem 0; border-bottom:.5px solid var(--line);}
  .identity .facts .fact small{margin:0; flex-shrink:0;} .identity .facts .fact > span{text-align:right; min-width:0;}
  .club-grid{grid-template-columns:1fr; gap:.5rem;} .club{display:grid; grid-template-columns:minmax(0,1fr) auto; column-gap:.75rem; align-items:center; padding:.6rem .85rem;}
  .club-line{margin:0; grid-column:2; grid-row:1;} .club .spark{grid-column:1 / -1; height:26px; margin-top:.25rem;} }
@media(prefers-reduced-motion:reduce){*{transition:none!important;scroll-behavior:auto!important;}}
</style>
"""


def e(value):
    return escape(str(value), quote=True)


def inject_mobile_css():
    st.markdown(CSS, unsafe_allow_html=True)


def hero(title, subtitle=""):
    st.markdown(f"<div class='pagehead'><h1>{e(title)}</h1><p>{e(subtitle)}</p></div>", unsafe_allow_html=True)


def section(title, subtitle=""):
    st.markdown(f"<div class='section-title'><h2>{e(title)}</h2><p>{e(subtitle)}</p></div>", unsafe_allow_html=True)


# Line icons for headline cards, drawn in the accent colour.
ICONS = {"games": "<path d='M4 6h12v10H4z'/><path d='M4 9h12M7 4v3M13 4v3'/>",
         "players": "<circle cx='10' cy='7' r='3'/><path d='M4 17c0-3 2.7-5 6-5s6 2 6 5'/>",
         "teams": "<path d='M10 3l6 2v5c0 3.5-2.5 6-6 7-3.5-1-6-3.5-6-7V5z'/>",
         "rate": "<path d='M4 14l4-5 3 3 5-7'/><path d='M4 17h12'/>"}


def rank_bar(rank):
    """A thin bar filled to a 0-100 rank among peers, in that rank's colour; empty markup when there is no rank."""
    if rank is None or pd.isna(rank):
        return ""
    return (f"<div class='rankbar' role='img' aria-label='Rank {rank:.0f} of 100 among peers'>"
            f"<i style='width:{max(rank, 3):.0f}%;background:{rank_color(rank)}'></i></div>")


def stat_cards(cards, cols=4):
    """Headline numbers. Each card: label, value, optional sub and delta (text, tone), icon (a key of ICONS) and
    rank (0-100 among peers, drawn as a bar)."""
    items = ""
    for c in cards:
        value, delta, rank = str(c["value"]), c.get("delta"), c.get("rank")
        chip = f"<span class='delta {e(delta[1] or '')}'>{e(delta[0])}</span>" if delta else ""
        note = f"<div class='metric-note'>{e(c['sub'])}</div>" if c.get("sub") else ""
        icon = (f"<span class='metric-ico'><svg viewBox='0 0 20 20' fill='none' stroke='currentColor' stroke-width='1.6' stroke-linecap='round' "
                f"stroke-linejoin='round' aria-hidden='true'>{ICONS[c['icon']]}</svg></span>") if c.get("icon") else ""
        bar = rank_bar(rank) + (f"<div class='metric-note'>Rank {rank:.0f} of 100</div>" if rank is not None and pd.notna(rank) else "")
        items += (f"<div class='metric-cell'><div class='metric-head'>{icon}<div class='metric-name'>{e(c['label'])}</div></div>"
                  f"<div class='metric-value{' txt' if len(value) > 7 else ''}'>{e(value)}</div>{chip}{note}{bar}</div>")
    st.markdown(f"<div class='metric-strip' style='--n:{cols}'>{items}</div>", unsafe_allow_html=True)


def league_delta(value, league, key, kind):
    """How far this value sits from the league, and whether that is the good side."""
    if value is None or league is None or pd.isna(value) or pd.isna(league) or key == "IP":
        return None
    gap = value - league
    if fmt(abs(gap), key) == fmt(0, key):  # a gap too small to show is no gap
        return ("level with league", None)
    wanted = direction(key, kind)
    tone = None if wanted not in ("Higher", "Lower") else ("good" if (gap > 0) == (wanted == "Higher") else "bad")
    return (f"{fmt(abs(gap), key)} {'above' if gap > 0 else 'below'} league", tone)


def change_delta(new, old, key, kind, word=("up", "down")):
    """How far `new` moved from `old`, signed, and whether that move is the good side: (text, tone) or None."""
    if new is None or old is None or pd.isna(new) or pd.isna(old) or key == "IP":
        return None
    gap = new - old
    if fmt(abs(gap), key) == fmt(0, key):
        return ("no change", None)
    wanted = direction(key, kind)
    tone = None if wanted not in ("Higher", "Lower") else ("good" if (gap > 0) == (wanted == "Higher") else "bad")
    return (f"{'+' if gap > 0 else '−'}{fmt(abs(gap), key)}", tone)


def sparkline(values, width=120, height=30):
    """An inline line for a short series around zero: green when it ends at or above zero, clay below."""
    values = [float(v) for v in values]
    if len(values) < 2:
        return "<svg class='spark' viewBox='0 0 120 30'></svg>"
    low, high = min(values + [0]), max(values + [0])
    scale = (height - 4) / ((high - low) or 1)
    y = lambda v: height - 2 - (v - low) * scale
    points = " ".join(f"{i * width / (len(values) - 1):.1f},{y(v):.1f}" for i, v in enumerate(values))
    color = ACCENT if values[-1] >= 0 else BAD
    return (f"<svg class='spark' viewBox='0 0 {width} {height}' preserveAspectRatio='none' role='img' aria-label='Wins minus losses through the season'>"
            f"<line x1='0' x2='{width}' y1='{y(0):.1f}' y2='{y(0):.1f}' stroke='#c9d3c5' stroke-dasharray='3 3' vector-effect='non-scaling-stroke'/>"
            f"<polyline points='{points}' fill='none' stroke='{color}' stroke-width='2' stroke-linejoin='round' vector-effect='non-scaling-stroke'/></svg>")


def club_cards(rows):
    """One card per club: logo, name, record, run difference and the path of its season. `logo` is trusted markup."""
    items = ""
    for r in rows:
        tone = "good" if r["margin"] > 0 else "bad" if r["margin"] < 0 else ""
        items += (f"<div class='club'><div class='club-head'>{r['logo']}<b title='{e(r['name'])}'>{e(r['name'])}</b></div>"
                  f"<div class='club-line'><span class='club-record'>{e(r['record'])}</span>"
                  f"<span class='delta {tone}'>{e(r['diff'])}</span></div>{sparkline(r['path'])}</div>")
    st.markdown(f"<div class='club-grid'>{items}</div>", unsafe_allow_html=True)


def key_facts(items):
    """A tidy grid of small labelled figures: every cell one line, all the same height."""
    cells = "".join(f"<div><small>{e(k)}</small><b>{e(v)}</b></div>" for k, v in items)
    st.markdown(f"<div class='key-facts'>{cells}</div>", unsafe_allow_html=True)


# One diverging scale for "better or worse than the level's average": orange below, a neutral midpoint, blue above.
# The number and the word always sit beside the colour, so it is never the only signal.
BAND = [(70, "#0062cc", "Elite"), (60, "#007aff", "Plus"), (55, "#6cb4ff", "Above avg"), (50, "#c7c7cc", "Average"),
        (45, "#ffc470", "Below avg"), (40, "#ffab3d", "Fringe"), (0, "#ff9500", "Poor")]


def grade_band(grade):
    """(colour, word) for a 20-80 grade."""
    return next((color, word) for floor, color, word in BAND if grade >= floor)


def rank_color(rank):
    """The same scale for a 0-100 rank among peers."""
    return "#0062cc" if rank >= 85 else "#007aff" if rank >= 70 else "#6cb4ff" if rank >= 55 else "#c7c7cc" if rank >= 45 else \
        "#ffc470" if rank >= 30 else "#ff9500"


def grade_tiles(grades, notes=None):
    """One tile per tool: the 20-80 grade, a word for it and a small gauge with a tick at 50. `grades` maps tool -> grade or NaN;
    `notes` gives the reason under an N/A tile (default: no peers)."""
    tiles = ""
    for tool, grade in grades.items():
        if pd.isna(grade):
            tiles += f"<div class='grade na'><small>{e(tool)}</small><div class='num'><b>N/A</b><span>{e((notes or {}).get(tool, 'no peers'))}</span></div><div class='gauge'><u></u></div></div>"
            continue
        color, word = grade_band(grade)
        fill = f"<i style='width:{(grade - 20) / 60 * 100:.0f}%;background:{color}'></i>"
        tiles += (f"<div class='grade'><small>{e(tool)}</small><div class='num'><b>{int(grade)}</b><span>{e(word)}</span></div>"
                  f"<div class='gauge' role='img' aria-label='{e(tool)} {int(grade)} on the 20 to 80 scale'>{fill}<u></u></div></div>")
    st.markdown(f"<div class='grades'>{tiles}</div>", unsafe_allow_html=True)


def rings(items):
    """Activity-style rings: each item is (name, share 0-1, text, note, colour); the ring fills to the share."""
    cards = ""
    for name, share, text, note, color in items:
        share = 0 if pd.isna(share) else min(max(float(share), 0), 1)
        arc = 2 * np.pi * 26
        cards += (f"<div class='ring'><svg viewBox='0 0 64 64' role='img' aria-label='{e(name)} {e(text)}'>"
                  f"<circle cx='32' cy='32' r='26' fill='none' stroke='rgba(118,118,128,.16)' stroke-width='8'/>"
                  f"<circle cx='32' cy='32' r='26' fill='none' stroke='{color}' stroke-width='8' stroke-linecap='round' "
                  f"stroke-dasharray='{arc * share:.1f} {arc:.1f}' transform='rotate(-90 32 32)'/></svg>"
                  f"<div><small>{e(name)}</small><b>{e(text)}</b><span>{e(note)}</span></div></div>")
    st.markdown(f"<div class='rings' style='--n:{len(items)}'>{cards}</div>", unsafe_allow_html=True)


def trait_cards(strengths, weaknesses):
    """Two cards, strengths and weaknesses, one line per measure: name, value, and where it ranks. Each item is (name, value, tag)."""
    cards = ""
    for title, items, kind in (("Strengths", strengths, "good"), ("Weaknesses", weaknesses, "bad")):
        rows = "".join(f"<div class='row'><span>{e(name)}</span><b>{e(value)}</b><em>{e(tag)}</em></div>" for name, value, tag in items)
        cards += f"<div class='trait {kind}'><h4>{title}</h4>{rows or '<div class=none>None in the top or bottom 30% of peers.</div>'}</div>"
    st.markdown(f"<div class='traits'>{cards}</div>", unsafe_allow_html=True)


def flag_list(texts):
    """Plain-language cautions, one row each; an empty list says nothing stood out."""
    rows = "".join(f"<div class='flag'>{e(t)}</div>" for t in texts) or "<div class='flag clear'>Nothing stands out.</div>"
    st.markdown(f"<div class='flags'>{rows}</div>", unsafe_allow_html=True)


def metric_columns(columns, extra=None):
    """Short conventional headers (OPS, K%) with the full name on hover, so a wide table fits the page."""
    config = {c: st.column_config.Column(code(c), help=label(c)) for c in columns if c in METRICS or c in COUNT_NAMES}
    return {**config, **(extra or {})}


# Card titles short enough to stay on one line on a phone.
CARD_NAMES = {"OPS": "OPS", "OBP": "On-base %", "ISO": "Power (ISO)", "K_pct": "Strikeout rate", "BB_pct": "Walk rate",
              "ERA": "ERA", "WHIP": "WHIP", "K_BB_pct": "K minus BB %", "IP": "Innings", "AVG": "Average", "SLG": "Slugging %"}


def card_name(key):
    return CARD_NAMES.get(key, code(key))


def scope_bar(items):
    cells = "".join(f"<div><small>{e(k)}</small><b>{e(v)}</b></div>" for k, v in items)
    st.markdown(f"<div class='scope'>{cells}</div>", unsafe_allow_html=True)


def brief(title, text):
    st.markdown(f"<div class='note'><h4>{e(title)}</h4><p>{e(text)}</p></div>", unsafe_allow_html=True)


def note_grid(cards, cols=2):
    """Equal-height explanation cards, so a row never ends ragged."""
    items = "".join(f"<div class='note'><h4>{e(t)}</h4><p>{e(body)}</p></div>" for t, body in cards)
    st.markdown(f"<div class='note-grid' style='--n:{cols}'>{items}</div>", unsafe_allow_html=True)


def steps(items):
    """A numbered routine."""
    cells = "".join(f"<div class='step'><b>{e(t)}</b><span>{e(body)}</span></div>" for t, body in items)
    st.markdown(f"<div class='steps'>{cells}</div>", unsafe_allow_html=True)


def coverage(text):
    st.markdown(f"<div class='coverage'><b>Note</b><span>{e(text)}</span></div>", unsafe_allow_html=True)


def identity(title, image_html="", facts=(), now_html="", now_sub=""):
    """Header: photo, name, then labelled facts. `now_html` is trusted markup (a level chip)."""
    photo = f"<div class='identity-photo'>{image_html}</div>" if image_html else ""
    cells = "".join(f"<div class='fact'><small>{e(k)}</small><span>{e(v)}</span></div>" for k, v in facts)
    if now_html:
        sub = f"<span class='sub'>{e(now_sub)}</span>" if now_sub else ""
        cells += f"<div class='fact'><small>Today</small><span>{now_html}{sub}</span></div>"
    st.markdown(f"<div class='identity'>{photo}<div><h1>{e(title)}</h1><div class='facts'>{cells}</div></div></div>", unsafe_allow_html=True)


def fmt(value, key=None, digits=2):
    if value is None or pd.isna(value) or (isinstance(value, (float, np.floating)) and not np.isfinite(value)):
        return "N/A"
    if key == "IP":
        return innings_text(round(value * 3))
    pattern = METRICS[key][3] if key in METRICS else (",.0f" if key else f".{digits}f")
    return format(value, pattern)


PCT_NAMES = {"BB_pct": "Walk %", "K_pct": "Strikeout %", "K_BB_pct": "K minus BB %"}
HEADERS = {**PCT_NAMES, "G": "Games", "PA": "Plate appearances", "AB": "At-bats", "H": "Hits", "HR": "Home runs", "RBI": "Runs batted in", "BB": "Walks",
           "SO": "Strikeouts", "AVG": "Batting avg", "OBP": "On-base %", "SLG": "Slugging %", "IP": "Innings", "GS": "Starts", "K9": "K per 9", "BB9": "BB per 9",
           "Org": "Parent club today", "Org today": "Parent club today", "TB": "Total bases"}


# Dataset columns that are not metrics, named the way the app talks about them.
INTERNAL_FIELDS = ("raw_stats_json", "source_url", "fetched_at", "sport_id", "fip_raw", "fip_const")


def without_internals(df):
    """Drop the plumbing columns readers should never see."""
    return df.drop(columns=[c for c in df.columns if c in INTERNAL_FIELDS], errors="ignore")


FIELD_NAMES = {"game_pk": "Game ID", "game_date": "Game date", "player_id": "Player ID", "team_id": "Team ID",
               "league_id": "League ID", "sport_id": "Level ID", "pos_group": "Position group",
               "raw_stats_json": "Raw source JSON", "source_url": "Source URL", "game_type": "Game type", "is_home": "Home game", "team_level": "Level",
               "player_full_name": "Player", "team_name": "Team", "opponent_name": "Opponent",
               "league_name": "League", "fetched_at": "Fetched at", "IP_str": "Innings (source notation)"}


def field_name(column, kind):
    """A dataset column such as batting_PA shown as a person would say it."""
    column = str(column)
    if column in FIELD_NAMES:
        return FIELD_NAMES[column]
    bare = column.removeprefix(kind + "_")
    if bare in FIELD_NAMES:
        return FIELD_NAMES[bare]
    if bare in METRICS or bare in COUNT_NAMES:
        return label(bare)
    return bare.replace("_", " ").capitalize()


def plain(df):
    """Readable column headers. An internal key never reaches the screen."""
    return df.rename(columns=lambda c: HEADERS.get(c) or (label(c) if "_" in str(c) and not str(c).endswith("_id") else c))


def pretty(df):
    """Display copy of a metrics table: formatted numbers, readable percentage headers."""
    out = df.copy()
    for column in out.columns:
        if pd.api.types.is_numeric_dtype(out[column]):
            out[column] = out[column].map(lambda v, k=column: fmt(v, k))
    return plain(out)


def open_player(player_id, kind):
    """Send the reader to the Player lab with this player already chosen."""
    st.session_state["_goto_player"] = (int(player_id), kind)
    st.switch_page("pages/1_Player_Dashboard.py")


def player_labels(rows, kind, team=True):
    """{player_id: 'Name · LF · Team'} from each player's latest game, for a pick list. Two players who read the same get their ID."""
    spot = "player_position" if kind == "batting" else "role"
    last = rows.sort_values(["game_date", "game_pk"]).drop_duplicates("player_id", keep="last")
    parts = zip(last["player_full_name"], last[spot] if spot in last else [None] * len(last), last["team_name"] if team else [None] * len(last))
    text = pd.Series([" · ".join(str(p) for p in row if pd.notna(p) and p not in ("", "Unknown")) for row in parts], index=last["player_id"])
    return text.where(~text.duplicated(keep=False), text + " · ID " + text.index.astype(str)).to_dict()


def spark_area(values, color=ACCENT, width=120, height=32):
    """A small filled line for any short series, scaled to its own range; empty markup under two points."""
    values = [float(v) for v in (values if values is not None else []) if pd.notna(v)]
    if len(values) < 2:
        return "<span></span>"
    low, high = min(values), max(values)
    scale = (height - 6) / ((high - low) or 1)
    line = " ".join(f"{i * width / (len(values) - 1):.1f},{height - 3 - (v - low) * scale:.1f}" for i, v in enumerate(values))
    return (f"<svg class='spark' viewBox='0 0 {width} {height}' preserveAspectRatio='none' aria-hidden='true'>"
            f"<polygon points='0,{height} {line} {width},{height}' fill='{color}' opacity='.12'/>"
            f"<polyline points='{line}' fill='none' stroke='{color}' stroke-width='2' stroke-linejoin='round' vector-effect='non-scaling-stroke'/></svg>")


def peer_ranks(peers, keys, kind):
    """0-100 rank of every player on each measure, 100 always the good end: {key: Series indexed by player_id}."""
    out, table = {}, peers.set_index("player_id")
    for key in keys:
        if key in table:
            pct = table[key].rank(pct=True) * 100
            out[key] = 100 - pct if direction(key, kind) == "Lower" else pct
    return out


# What a player card shows: the big number, then three small ones with rank bars.
CARD_STATS = {"batting": ("OPS", ("AVG", "HR", "K_pct")), "pitching": ("ERA", ("WHIP", "K9", "K_BB_pct"))}


def player_grid(table, kind, key, chips=None, paths=None, peers=None, ranked=False, big=None, step=12):
    """Player cards, three to a row and `step` at a time. The whole card is a button that opens that player's page.

    `table` is `player_table` rows in the order to show. `chips` maps a player ID to trusted markup for the card's corner and
    `paths` to the values of its small trend line. Rank bars compare with `peers` (default: the table itself). `big` puts
    another measure in the large slot (the one the list is ranked by).
    """
    if table.empty:
        return
    trend, minis = CARD_STATS[kind]
    big = big or trend
    minis = tuple(trend if k == big else k for k in minis)
    ranks = peer_ranks(table if peers is None else peers, minis, kind)
    shown = st.session_state.get(f"{key}_n", step)
    rows = table.head(shown).to_dict("records")
    for at in range(0, len(rows), 3):
        for column, (place, r) in zip(st.columns(3, gap="medium"), enumerate(rows[at:at + 3], at + 1)):
            pid = int(r["player_id"])
            sample = f"{fmt(r.get('PA'), 'PA')} PA" if kind == "batting" else f"{fmt(r.get('IP'), 'IP')} IP"
            logo = team_logo_html(r["team_id"], 16) if pd.notna(r.get("team_id")) else ""
            stats = "".join(f"<div><small>{e(code(k))}</small><b>{e(fmt(r.get(k), k))}</b>{rank_bar(ranks[k].get(pid) if k in ranks else None)}</div>"
                            for k in minis)
            line = spark_area(paths.get(pid)) if paths is not None else ""
            path = f"<small>{e(code(trend))} this season</small>{line}" if line.startswith("<svg") else ""
            badge = f"<span class='pc-rank {'r%d' % place if place <= 3 else ''}'>{place}</span>" if ranked else "<span></span>"
            card = (f"<div class='pc-top'>{badge}{(chips or {}).get(pid, '')}</div>"
                    f"<div class='pc-who'>{player_photo_html(pid, 52)}<div><b>{e(r['Player'])}</b>"
                    f"<span>{logo}<i>{e(r.get('Team') or '')} · {e(sample)}</i></span></div></div>"
                    f"<div class='pc-main'><div><small>{e(card_name(big))}</small><b>{e(fmt(r.get(big), big))}</b></div>"
                    f"<div>{path}</div></div><div class='pc-stats'>{stats}</div>")
            with column, st.container(key=f"pcard_{key}_{pid}"):
                st.markdown(card, unsafe_allow_html=True)
                if st.button(f"Open {r['Player']}", key=f"open_{key}_{pid}"):
                    open_player(pid, kind)
    rest = len(table) - shown
    if rest > 0 and st.button(f"Show {min(step, rest)} more", key=f"{key}_more"):
        st.session_state[f"{key}_n"] = shown + step
        st.rerun()


def profile_hero(name, photo_html, line, logo_html="", now_html="", now_sub="", view="", bio=()):
    """Player header card: photo over a soft band, the name, where he plays, where he is today, then bio cells.

    `photo_html`, `logo_html` and `now_html` are trusted markup. `line` is plain parts, the first in bold. `bio` is (label, value, sub).
    """
    parts = "".join(f"<b>{e(p)}</b>" if i == 0 else f"<span class='dot'>{e(p)}</span>" for i, p in enumerate(x for x in line if x and x != "Unknown"))
    now = "".join(f"<span>{e(x)}</span>" for x in (now_sub, view) if x)
    cells = "".join(f"<div><small>{e(k)}</small><b title='{e(v)}'>{e(v)}</b>" + (f"<span>{e(s)}</span>" if s else "") + "</div>" for k, v, s in bio)
    st.markdown(f"<div class='phero'><div class='phero-band'></div><div class='phero-body'><div class='phero-photo'>{photo_html}</div>"
                f"<div class='phero-main'><h1>{e(name)}</h1><div class='phero-line'>{logo_html}{parts}</div>"
                f"<div class='phero-now'>{now_html}{now}</div></div></div>"
                + (f"<div class='phero-bio'>{cells}</div>" if cells else "<div style='height:1rem'></div>") + "</div>", unsafe_allow_html=True)


def chart(fig, key=None, bar=False):
    # No toolbar by default: zoom and pan tools cover the labels of small charts. `bar=True` brings back the picture button.
    st.plotly_chart(fig, width="stretch", theme=None, key=key,
                    config={"displaylogo": False, "responsive": True, "displayModeBar": bar, "toImageButtonOptions": {"format": "png", "scale": 2},
                            "modeBarButtonsToRemove": ["zoom2d", "pan2d", "select2d", "lasso2d", "zoomIn2d", "zoomOut2d",
                                                       "autoScale2d", "resetScale2d"]})


def download_button(df, filename, label="Download table", key=None):
    st.download_button(label, df.to_csv(index=False).encode("utf-8-sig"), file_name=filename, mime="text/csv", key=key)


def stat_sheet(line, context, kind):
    rows = []
    for key in keys_for(kind):
        effective = "IP" if key == "IP_str" else key
        value = line.get(effective, np.nan)
        is_rate = key in METRICS and key != "IP"
        rows.append({"Metric": label(key), "Code": code(key), "Value": fmt(value, effective),
                     "League rate": fmt(context.get(key), key) if is_rate else "Not comparable as a total",
                     "Read it as": definition(key, kind), "Direction": direction(key, kind),
                     "Availability": "Available" if pd.notna(value) else "Missing or undefined"})
    return pd.DataFrame(rows)


def sample_note(line, kind):
    count, unit = (line.get("PA", 0), "plate appearances") if kind == "batting" else (line.get("IP", 0), "innings")
    floor = 100 if kind == "batting" else 20
    if pd.isna(count) or count < floor:
        coverage(f"{fmt(count, 'PA' if kind == 'batting' else 'IP')} {unit} so far. Small sample.")


def metric_help(keys, kind):
    with st.expander("How to read these numbers"):
        for key in keys:
            st.markdown(f"**{label(key)}:** {definition(key, kind)}")


def footer():
    st.markdown("<div class='footer'>Farmboard. Game logs from the scanner, current levels from the MLB Stats API. Estimated metrics are labeled and missing values show as N/A.</div>", unsafe_allow_html=True)


def news_list(df):
    if df.empty:
        st.caption("No recent coverage found.")
        return
    for _, r in df.iterrows():
        when = r["published"]
        try:
            when = pd.to_datetime(when).strftime("%d %b %Y")
        except Exception:
            pass
        link = str(r["link"])
        link = link.replace("(", "%28").replace(")", "%29").replace(" ", "%20").replace("<", "%3C").replace(">", "%3E") if link.startswith(("https://", "http://")) else "#"
        st.markdown(
            f"**[{e(r['title'])}]({link})**  \n<span class='subtle'>{e(r['source'])}"
            + (f" · {e(when)}" if when else "") + "</span>",
            unsafe_allow_html=True,
        )
