"""Pitch summary tiles: velocity, spin and tilt, break, and release, for one pitcher and one pitch type or all of them.

Big numerals first, in the manner of a bullpen session screen; every tile says what it measures and for how many pitches.
"""
from html import escape

import numpy as np
import pandas as pd
import streamlit as st

# Short names for the pitch-type chips, by code.
SHORT = {"FF": "4-Seam", "SI": "Sinker", "FC": "Cutter", "SL": "Slider", "ST": "Sweeper", "CU": "Curve", "KC": "Knuckle curve", "CH": "Change",
         "FS": "Splitter", "KN": "Knuckleball", "SV": "Slurve", "EP": "Eephus", "FA": "Fastball", "CS": "Slow curve"}


def tilt_clock(axis):
    """Spin axis in degrees (180 is pure backspin) as the clock face a pitcher reads it on: 12:00 is backspin, 3:00 spin toward first base."""
    if pd.isna(axis):
        return "N/A"
    minutes = round(((axis + 180) % 360) / 360 * 720) % 720  # 720 minutes on a clock face
    hours, minute = divmod(minutes, 60)
    return f"{hours or 12}:{minute:02d}"


def circular_mean(degrees):
    """The mean of angles (a spin axis of 359 and one of 1 average to 0, not 180); NaN when there are none."""
    values = pd.to_numeric(pd.Series(degrees), errors="coerce").dropna().to_numpy()
    return float(np.degrees(np.arctan2(np.sin(np.radians(values)).mean(), np.cos(np.radians(values)).mean())) % 360) if len(values) else np.nan


def release_angles(df):
    """Vertical and horizontal release angle in degrees from the release velocity: how steeply and how far across the ball leaves the hand."""
    vx, vy, vz = (pd.to_numeric(df[c], errors="coerce") for c in ("vx0", "vy0", "vz0"))
    return np.degrees(np.arctan2(vz, -vy)), np.degrees(np.arctan2(vx, -vy))


def summary(df):
    """The numbers the tiles show, for a frame of one pitcher's pitches (tracked or not)."""
    tracked = df[df["start_speed"].notna()]
    vertical, horizontal = release_angles(tracked) if len(tracked) else (pd.Series(dtype=float), pd.Series(dtype=float))
    mean = lambda column: pd.to_numeric(tracked[column], errors="coerce").mean() if len(tracked) else np.nan
    return {"pitches": len(df), "tracked": len(tracked), "avg": mean("start_speed"), "top": pd.to_numeric(tracked["start_speed"], errors="coerce").max() if len(tracked) else np.nan,
            "spin": mean("spin_rate"), "tilt": circular_mean(tracked["spin_direction"]) if len(tracked) else np.nan,
            "rise": mean("break_vertical_induced"), "side": mean("pfx_x"), "height": mean("release_z"), "across": mean("release_x"),
            "reach": mean("extension"), "vertical_angle": vertical.mean() if len(vertical) else np.nan, "horizontal_angle": horizontal.mean() if len(horizontal) else np.nan}


def _n(value, digits=1, unit=""):
    return "N/A" if pd.isna(value) else f"{value:,.{digits}f}{unit}"


def _dial(axis):
    """A small clock face with the average tilt as a hand and the ball at its tip."""
    if pd.isna(axis):
        return "<svg viewBox='0 0 64 64'><circle cx='32' cy='32' r='26' fill='none' stroke='rgba(118,118,128,.2)' stroke-width='2'/></svg>"
    angle = np.radians(((axis + 180) % 360))  # clock angle from 12:00, clockwise
    x, y = 32 + 19 * np.sin(angle), 32 - 19 * np.cos(angle)
    return ("<svg viewBox='0 0 64 64' role='img' aria-label='Spin tilt'><circle cx='32' cy='32' r='26' fill='#fff' stroke='rgba(118,118,128,.28)' stroke-width='2'/>"
            "<g stroke='rgba(118,118,128,.45)' stroke-width='1.5'><line x1='32' y1='7' x2='32' y2='12'/><line x1='57' y1='32' x2='52' y2='32'/>"
            "<line x1='32' y1='57' x2='32' y2='52'/><line x1='7' y1='32' x2='12' y2='32'/></g>"
            f"<line x1='32' y1='32' x2='{x:.1f}' y2='{y:.1f}' stroke='#007aff' stroke-width='3' stroke-linecap='round'/>"
            f"<circle cx='{x:.1f}' cy='{y:.1f}' r='5' fill='#007aff' stroke='#fff' stroke-width='2'/><circle cx='32' cy='32' r='2.5' fill='#1c1c1e'/></svg>")


def _break_plot(side, rise):
    """A square plot of side movement against induced rise, 30 inches either way, with the average as a ring."""
    if pd.isna(side) or pd.isna(rise):
        return "<svg viewBox='0 0 64 64'><rect x='4' y='4' width='56' height='56' rx='10' fill='#fff' stroke='rgba(118,118,128,.28)' stroke-width='2'/></svg>"
    x, y = 32 + np.clip(side, -30, 30) / 30 * 26, 32 - np.clip(rise, -30, 30) / 30 * 26
    return ("<svg viewBox='0 0 64 64' role='img' aria-label='Break'><rect x='4' y='4' width='56' height='56' rx='10' fill='#fff' stroke='rgba(118,118,128,.28)' stroke-width='2'/>"
            "<line x1='32' y1='8' x2='32' y2='56' stroke='rgba(118,118,128,.35)'/><line x1='8' y1='32' x2='56' y2='32' stroke='rgba(118,118,128,.35)'/>"
            f"<circle cx='{x:.1f}' cy='{y:.1f}' r='6' fill='#fff' stroke='#007aff' stroke-width='3'/><circle cx='{x:.1f}' cy='{y:.1f}' r='2' fill='#007aff'/></svg>")


def hero(df, name):
    """Velocity, spin and tilt, break and release tiles for `df` (one pitch type, or all of a pitcher's), `name` saying which."""
    t = summary(df)
    e = escape
    if not t["tracked"]:
        st.markdown("<div class='note'><p>No tracked pitches here: speed, spin, break and release need Triple-A (2023 on) or a tracked Single-A park.</p></div>", unsafe_allow_html=True)
        return
    note = f"{t['tracked']:,} tracked of {t['pitches']:,} {e(name)} pitches"
    st.markdown(
        "<div class='pitchhero'>"
        f"<div class='ph velo'><small>Velocity · {e(name)}</small><div class='big'><b>{_n(t['avg'])}</b><i>mph</i></div>"
        f"<div class='duo'><span><small>Average</small>{_n(t['avg'], 0)}</span><span><small>Top</small>{_n(t['top'], 0)}</span><span><small>Pitches</small>{t['pitches']:,}</span></div></div>"
        f"<div class='ph spin'><small>Spin and tilt</small><div class='spinrow'>{_dial(t['tilt'])}<div><div class='big'><b>{_n(t['spin'], 0)}</b><i>rpm</i></div>"
        f"<span class='sub'>Tilt {tilt_clock(t['tilt'])} · 12:00 is backspin</span></div></div></div>"
        f"<div class='ph brk'><small>Break</small><div class='spinrow'>{_break_plot(t['side'], t['rise'])}<div class='pair'>"
        f"<div><b>{_n(t['rise'], 1, chr(34))}</b><span class='sub'>Induced vertical</span></div><div><b>{_n(t['side'], 1, chr(34))}</b><span class='sub'>Horizontal</span></div></div></div></div>"
        "<div class='ph rel'><small>Release</small><div class='quad'>"
        f"<div><span class='sub'>Angle</span><b>{_n(t['vertical_angle'], 1, '°')}</b></div><div><span class='sub'>Height</span><b>{_n(t['height'], 1, ' ft')}</b></div>"
        f"<div><span class='sub'>Across</span><b>{_n(t['horizontal_angle'], 1, '°')}</b></div><div><span class='sub'>Side</span><b>{_n(t['across'], 1, ' ft')}</b></div>"
        f"<div><span class='sub'>Reach</span><b>{_n(t['reach'], 1, ' ft')}</b></div></div></div>"
        "</div>"
        f"<p class='subtle' style='margin:-.4rem 0 1rem'>{note}. Release angle is how steeply the ball leaves the hand; across is how far toward the side.</p>",
        unsafe_allow_html=True)
