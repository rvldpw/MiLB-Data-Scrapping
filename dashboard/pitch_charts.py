"""Plotly charts for pitch location, movement, speed, batted balls and ranks. Plate charts use the catcher's view.

Colour roles: pitch types and kinds of contact are categorical (one fixed colour each, from a palette checked for
colour-blind separation); heat is one green ramp light to dark; a rank against peers is one diverging scale, clay below
average, grass above, with the number always printed beside it.
"""
import numpy as np
import pandas as pd
import plotly.graph_objects as go

from dashboard.charts import rank_bars, style  # noqa: F401  (rank_bars is drawn here too)
from dashboard.pitch_metrics import PLATE_HALF_WIDTH
from dashboard.ui import CARD, INK, LINE, MUTED

# Fixed colour for each pitch type (code), never reassigned when a filter hides some: fastball, sinker, cutter, slider,
# sweeper, curveball, changeup, splitter. Anything else is grey.
TYPE_COLOR = {"FF": "#2a78d6", "SI": "#eb6834", "FC": "#1baf7a", "SL": "#eda100", "ST": "#e87ba4", "CU": "#008300",
              "CH": "#6250d6", "FS": "#e34948"}
OTHER_COLOR = "#8d978f"
# Kinds of batted ball, in the order of the launch angle that makes them.
CONTACT = {"ground_ball": ("Ground ball", "#2a78d6"), "line_drive": ("Line drive", "#eb6834"), "fly_ball": ("Fly ball", "#1baf7a"),
           "popup": ("Popup", "#eda100")}
HEAT = [[0, "#eaf3ff"], [1, "#6cb4ff"]]  # one hue, light to dark; the darkest cell still takes dark text
EXIT_RAMP = [[0, "#d6e9ff"], [1, "#0050b3"]]
HOME = (125.42, 199.02)  # home plate on MLB's batted-ball grid; one pixel is about 2.5 feet
FOOT = .4  # pixels to a foot
FENCE = 400 * FOOT
RING = dict(width=1.5, color=CARD)  # the surface-coloured ring that keeps overlapping dots apart


def _kinds(df):
    """(name, rows, colour) for each pitch type, the most thrown first."""
    names = df["pitch_type"].fillna("Unknown")
    out = []
    for name in names.value_counts().index:
        part = df[names.eq(name)]
        code = part["pitch_type_code"].dropna().iloc[0] if part["pitch_type_code"].notna().any() else None
        out.append((name, part, TYPE_COLOR.get(code, OTHER_COLOR)))
    return out


def _legend(fig):
    fig.update_layout(legend=dict(orientation="h", y=1.07, x=0, yanchor="bottom", font=dict(size=12, color=INK), itemsizing="constant"))
    return fig


def _plate(fig, df):
    """The average strike zone with its nine cells and the plate, over a faint shadow zone."""
    top = df["sz_top"].mean() if df["sz_top"].notna().any() else 3.4
    bottom = df["sz_bottom"].mean() if df["sz_bottom"].notna().any() else 1.5
    w, pad = PLATE_HALF_WIDTH, .25
    fig.add_shape(type="rect", x0=-w - pad, x1=w + pad, y0=bottom - pad, y1=top + pad, line_width=0, fillcolor="rgba(20,35,27,.045)", layer="below")
    for i in (1, 2):
        x, y = -w + 2 * w * i / 3, bottom + (top - bottom) * i / 3
        fig.add_shape(type="line", x0=x, x1=x, y0=bottom, y1=top, line=dict(color=LINE, width=1), layer="below")
        fig.add_shape(type="line", x0=-w, x1=w, y0=y, y1=y, line=dict(color=LINE, width=1), layer="below")
    fig.add_shape(type="rect", x0=-w, x1=w, y0=bottom, y1=top, line=dict(color=INK, width=1.5), layer="above")
    fig.add_shape(type="path", path=f"M {-w},0.32 L {w},0.32 L {w},0.18 L 0,0.04 L {-w},0.18 Z", fillcolor="#ffffff", line=dict(color=MUTED, width=1))
    fig.update_xaxes(range=[-2.2, 2.2], tickvals=[-2, -1, 0, 1, 2], title="Feet from the middle of the plate · catcher's view", showgrid=False,
                     scaleanchor="y", scaleratio=1, constrain="domain", zeroline=False)
    fig.update_yaxes(range=[0, 5], tickvals=[0, 1, 2, 3, 4, 5], title="Height (ft)", constrain="domain")
    return fig


def location_scatter(df, height=440, legend=True):
    """Every tracked pitch where it crossed the plate, one colour per pitch type."""
    df = df[df["plate_x"].notna() & df["plate_z"].notna()]
    fig = go.Figure()
    for name, part, color in _kinds(df):
        fig.add_trace(go.Scatter(
            x=part["plate_x"], y=part["plate_z"], mode="markers", name=f"{name} ({len(part)})",
            marker=dict(size=10, color=color, opacity=.88, line=RING),
            customdata=np.c_[part["start_speed"].round(1), part["call"].fillna(""), part["game_date"].dt.strftime("%d %b %Y")],
            hovertemplate="<b>%{customdata[0]} mph</b> · " + name + "<br>%{customdata[1]}<br>%{customdata[2]}<extra></extra>"))
    return style(_legend(_plate(fig, df)) if legend else _plate(fig, df).update_layout(showlegend=False), height)


def location_heat(df, measure):
    """Half-foot cells across the plate: pitch count, share of swings that missed, or average exit speed."""
    df = df[df["plate_x"].notna() & df["plate_z"].notna()]
    xs, zs = np.arange(-2, 2.01, .5), np.arange(.5, 4.51, .5)
    where = lambda part, weights=None: np.histogram2d(part["plate_x"], part["plate_z"], bins=[xs, zs], weights=weights)[0].T
    flag = lambda column: df[column].astype("boolean").fillna(False).astype(bool)
    if measure == "Pitches":
        grid, shown, title = where(df), "{:.0f}", "Pitches"
        grid = np.where(grid > 0, grid, np.nan)
    elif measure == "Swing-and-miss rate":
        swings, whiffs = where(df[flag("is_swing")]), where(df[flag("is_whiff")])
        grid = np.where(swings >= 5, np.divide(whiffs, swings, out=np.full_like(swings, np.nan), where=swings > 0), np.nan)
        shown, title = "{:.0%}", "Whiff rate"
    else:
        hit = df[df["launch_speed"].notna()]
        count, total = where(hit), where(hit, hit["launch_speed"])
        grid = np.where(count >= 3, np.divide(total, count, out=np.full_like(total, np.nan), where=count > 0), np.nan)
        shown, title = "{:.0f}", "Exit mph"
    centers = ((xs[:-1] + xs[1:]) / 2, (zs[:-1] + zs[1:]) / 2)
    fig = go.Figure(go.Heatmap(
        x=centers[0], y=centers[1], z=grid, colorscale=HEAT, hoverongaps=False, xgap=2, ygap=2,  # the 2px surface gap between cells
        text=[[shown.format(v) if pd.notna(v) else "" for v in row] for row in grid], texttemplate="%{text}", textfont=dict(size=11, color=INK),
        hovertemplate="%{text}<extra>" + title + "</extra>",
        colorbar=dict(title=dict(text=title, side="top", font=dict(size=11, color=MUTED)), thickness=8, len=.7, tickfont=dict(size=10, color=MUTED), outlinewidth=0)))
    return style(_plate(fig, df), 440)


def _dots(fig, df, x, y, legend=True):
    """Dots per pitch type with a large average dot for each; the legend names them."""
    for name, part, color in _kinds(df):
        fig.add_trace(go.Scatter(x=part[x], y=part[y], mode="markers", name=name, legendgroup=name,
                                 marker=dict(size=8, color=color, opacity=.55, line=RING), hoverinfo="skip"))
        fig.add_trace(go.Scatter(x=[part[x].mean()], y=[part[y].mean()], mode="markers", legendgroup=name, showlegend=False,
                                 marker=dict(size=16, color=color, line=dict(width=2, color=CARD)),
                                 hovertemplate=f"<b>{name}</b><br>average of {len(part)} pitches<extra></extra>"))
    return _legend(fig) if legend else fig.update_layout(showlegend=False)


def movement_map(df, height=440, legend=True):
    """How each pitch type moves: side movement against induced vertical break, inches, catcher's view. Large dot: the average."""
    df = df[df["pfx_x"].notna() & df["break_vertical_induced"].notna()]
    fig = _dots(go.Figure(), df, "pfx_x", "break_vertical_induced", legend)
    fig.update_xaxes(title="Horizontal movement (in)", zeroline=True, zerolinecolor=LINE, showgrid=False, scaleanchor="y", scaleratio=1, constrain="domain")
    fig.update_yaxes(title="Induced vertical break (in)", zeroline=True, zerolinecolor=LINE, constrain="domain")
    return style(fig, height)


def release_map(df, height=440, legend=True):
    """Where each pitch type leaves the hand: side and height in feet, catcher's view, over the mound. Large dot: the average."""
    df = df[df["release_x"].notna() & df["release_z"].notna()]
    fig = _dots(go.Figure(), df, "release_x", "release_z", legend)
    fig.add_shape(type="path", path="M -4,0 Q 0,1.66 4,0 Z", fillcolor="rgba(118,118,128,.14)", line_width=0, layer="below")
    fig.add_shape(type="rect", x0=-1, x1=1, y0=.78, y1=.9, fillcolor="#ffffff", line=dict(color="rgba(118,118,128,.5)", width=1), layer="below")
    fig.update_xaxes(title="Release side (ft)", range=[-4, 4], zeroline=True, zerolinecolor=LINE, showgrid=False, scaleanchor="y", scaleratio=1, constrain="domain")
    fig.update_yaxes(title="Release height (ft)", range=[0, 8], constrain="domain")
    return style(fig, height)


def velocity_by_game(table):
    """Average speed of each pitch type in every outing; `table` has game_date, pitch_type, pitch_type_code and Velo."""
    fig = go.Figure()
    for name, part in table.groupby("pitch_type", sort=False):
        part = part.sort_values("game_date")
        color = TYPE_COLOR.get(part["pitch_type_code"].iloc[0], OTHER_COLOR)
        fig.add_trace(go.Scatter(x=part["game_date"], y=part["Velo"], mode="lines+markers", name=name,
                                 line=dict(width=2, color=color), marker=dict(size=8, color=color, line=dict(width=2, color=CARD)),
                                 hovertemplate="<b>%{y:.1f} mph</b><br>%{x|%d %b %Y}<extra>" + name + "</extra>"))
    fig.update_yaxes(title="Average speed (mph)")
    span = (table["game_date"].max() - table["game_date"].min()).days if len(table) else 0
    fig.update_xaxes(title=None, tickformat="%d %b", **({"dtick": 86400000} if span <= 10 else {}))  # one tick a day, never hourly
    return style(_legend(fig), 380)


def _field(fig):
    """A ball field seen from above, home plate at the bottom: outfield grass, the infield dirt, the diamond and the bases."""
    arc = np.radians(np.linspace(-45, 45, 60))

    def wedge(radius, fill, line):
        xs = [HOME[0], *(HOME[0] + radius * np.sin(arc)), HOME[0]]
        ys = [HOME[1], *(HOME[1] - radius * np.cos(arc)), HOME[1]]
        fig.add_trace(go.Scatter(x=xs, y=ys, mode="lines", fill="toself", fillcolor=fill, line=line, hoverinfo="skip", showlegend=False))

    wedge(FENCE, "#e9f2e3", dict(color=LINE, width=1.5))  # fair ground out to a 400 ft wall
    wedge(155 * FOOT, "#ecdfc7", dict(width=0))  # the infield dirt: 95 ft from the mound, which is 60.5 ft from home
    side = 90 * FOOT * np.sin(np.pi / 4)  # one base path, in pixels along each axis
    first, second, third = (HOME[0] + side, HOME[1] - side), (HOME[0], HOME[1] - 2 * side), (HOME[0] - side, HOME[1] - side)
    middle = (HOME[0], HOME[1] - side)
    grass = [(middle[0] + .8 * (x - middle[0]), middle[1] + .8 * (y - middle[1])) for x, y in (HOME, first, second, third, HOME)]
    fig.add_trace(go.Scatter(x=[p[0] for p in grass], y=[p[1] for p in grass], mode="lines", fill="toself", fillcolor="#e9f2e3", line=dict(width=0),
                             hoverinfo="skip", showlegend=False))
    for x, y, symbol, size in ((*first, "square", 7), (*second, "square", 7), (*third, "square", 7), (HOME[0], HOME[1] - 60.5 * FOOT, "circle", 9),
                               (*HOME, "pentagon", 9)):
        fig.add_trace(go.Scatter(x=[x], y=[y], mode="markers", marker=dict(size=size, symbol=symbol, color="#ffffff", line=dict(width=1, color=MUTED)),
                                 hoverinfo="skip", showlegend=False))
    return fig


def spray_chart(df, color_by="Type of contact"):
    """Balls in play where they landed on a field outline, home plate at the bottom. Hover for exit speed, angle and result."""
    df = df[df["hit_x"].notna() & df["hit_y"].notna()]
    fig = _field(go.Figure())
    info = np.c_[df["launch_speed"].round(1).astype(str).replace("nan", "n/a"), df["launch_angle"].round(0).astype(str).replace("nan", "n/a"),
                 df["pa_event"].fillna(""), df["game_date"].dt.strftime("%d %b %Y")]
    hover = "<b>%{customdata[2]}</b><br>%{customdata[0]} mph · %{customdata[1]}°<br>%{customdata[3]}<extra></extra>"
    if color_by == "Exit speed" and df["launch_speed"].notna().any():
        fig.add_trace(go.Scatter(x=df["hit_x"], y=df["hit_y"], mode="markers", showlegend=False, customdata=info, hovertemplate=hover,
                                 marker=dict(size=10, color=df["launch_speed"], colorscale=EXIT_RAMP, cmin=60, cmax=110, line=RING,
                                             colorbar=dict(title=dict(text="mph", side="top", font=dict(size=11, color=MUTED)), thickness=8, len=.6,
                                                           tickfont=dict(size=10, color=MUTED), outlinewidth=0))))
    else:
        kinds = df["trajectory"].where(df["trajectory"].isin(CONTACT), "other")
        for kind in [k for k in (*CONTACT, "other") if (kinds == k).any()]:
            part, (name, color) = df[kinds == kind], CONTACT.get(kind, ("Other", OTHER_COLOR))
            fig.add_trace(go.Scatter(x=part["hit_x"], y=part["hit_y"], mode="markers", name=f"{name} ({len(part)})", customdata=info[np.flatnonzero(kinds == kind)],
                                     hovertemplate=hover, marker=dict(size=10, color=color, opacity=.9, line=RING)))
    fig.update_xaxes(visible=False, range=[HOME[0] - FENCE * .76, HOME[0] + FENCE * .76], scaleanchor="y", scaleratio=1, constrain="domain")
    fig.update_yaxes(visible=False, range=[HOME[1] + 10, HOME[1] - FENCE - 8], constrain="domain")
    return style(_legend(fig), 360)


def launch_chart(df):
    """Exit speed against launch angle for balls in play, with the kinds of contact banded and the 95 mph line."""
    df = df[df["launch_speed"].notna() & df["launch_angle"].notna()]
    fig = go.Figure()
    bands = ((-90, 10, "GB", "rgba(20,35,27,.035)"), (10, 25, "LD", "rgba(20,35,27,0)"),
             (25, 50, "FB", "rgba(20,35,27,.035)"), (50, 90, "PU", "rgba(20,35,27,0)"))  # the legend spells them out
    for lo, hi, name, fill in bands:
        fig.add_vrect(x0=lo, x1=hi, fillcolor=fill, line_width=0, layer="below")
        fig.add_annotation(x=(lo + hi) / 2, y=1.0, yref="paper", yanchor="bottom", text=name, showarrow=False, font=dict(size=11, color=MUTED))
    fig.add_hline(y=95, line=dict(color=LINE, width=1))
    fig.add_annotation(x=-88, y=95, text="95 mph", showarrow=False, xanchor="left", yanchor="bottom", font=dict(size=10, color=MUTED))
    kinds = df["trajectory"].where(df["trajectory"].isin(CONTACT), "other")
    info = np.c_[df["pa_event"].fillna(""), df["game_date"].dt.strftime("%d %b %Y")]
    for kind in [k for k in (*CONTACT, "other") if (kinds == k).any()]:
        mask = (kinds == kind).to_numpy()
        name, color = CONTACT.get(kind, ("Other", OTHER_COLOR))
        fig.add_trace(go.Scatter(x=df.loc[mask, "launch_angle"], y=df.loc[mask, "launch_speed"], mode="markers", name=name, customdata=info[np.flatnonzero(mask)],
                                 marker=dict(size=10, color=color, opacity=.9, line=RING),
                                 hovertemplate="<b>%{y:.1f} mph</b> · %{x:.0f}°<br>%{customdata[0]}<br>%{customdata[1]}<extra></extra>"))
    fig.update_xaxes(title="Launch angle (degrees)", range=[-90, 90], tickvals=[-90, -45, 0, 45, 90], showgrid=False)
    fig.update_yaxes(title="Exit speed (mph)", range=[40, 120])
    return style(_legend(fig).update_layout(margin=dict(t=64)), 400)


# What a ball in play became, from the plate appearance's result. Hits carry colour; outs recede to grey.
OUTCOMES = [("Single", "#2a78d6"), ("Double", "#6250d6"), ("Triple", "#eda100"), ("Home run", "#e34948"), ("Error", "#eb6834"),
            ("Sacrifice", "#8d978f"), ("Out", "#c7c7cc")]
OUTCOME_OF = {"single": "Single", "double": "Double", "triple": "Triple", "home_run": "Home run", "field_error": "Error", "sac_fly": "Sacrifice",
              "sac_bunt": "Sacrifice", "sac_fly_double_play": "Sacrifice", "sac_bunt_double_play": "Sacrifice"}
# The corners of the barrel zone: from 98 mph at 26-30 degrees, widening a degree or so per mph up to 8-50 degrees at 116.
BARREL = ([98, 116, 120, 120, 116, 98, 98], [26, 8, 8, 50, 50, 30, 26])


def ev_la_polar(df):
    """Every ball in play as a dot: distance from the centre is exit speed, direction is launch angle, colour is what it became.

    The half disc is cut into ground balls, line drives, fly balls and popups; the shaded corner is the barrel zone.
    """
    df = df[df["launch_speed"].notna() & df["launch_angle"].notna()]
    fig = go.Figure()
    zones = ((-90, 10, "rgba(0,122,255,.045)"), (10, 25, "rgba(0,122,255,.10)"), (25, 50, "rgba(0,122,255,.045)"), (50, 90, "rgba(0,122,255,.10)"))
    fig.add_trace(go.Barpolar(theta=[(lo + hi) / 2 for lo, hi, _ in zones], width=[hi - lo for lo, hi, _ in zones], r=[120] * 4, marker=dict(color=[c for *_, c in zones], line_width=0),
                              hoverinfo="skip", showlegend=False))
    fig.add_trace(go.Barpolar(theta=[0], width=[180], base=95, r=[25], marker=dict(color="rgba(0,122,255,.07)", line_width=0), hoverinfo="skip", showlegend=False))
    fig.add_trace(go.Scatterpolar(r=BARREL[0], theta=BARREL[1], mode="lines", fill="toself", fillcolor="rgba(0,98,204,.22)", line=dict(color="rgba(0,98,204,.55)", width=1),
                                  name="Barrel zone", hoverinfo="skip"))
    names = df["pa_event_type"].map(OUTCOME_OF).fillna("Out")
    for name, color in OUTCOMES:
        part = df[names == name]
        if part.empty:
            continue
        fig.add_trace(go.Scatterpolar(r=part["launch_speed"], theta=part["launch_angle"], mode="markers", name=f"{name} ({len(part)})",
                                      customdata=np.c_[part["pa_event"].fillna(name), part["game_date"].dt.strftime("%d %b %Y")],
                                      marker=dict(size=10 if name != "Out" else 8, color=color, opacity=.9 if name != "Out" else .75, line=RING),
                                      hovertemplate="<b>%{customdata[0]}</b><br>%{r:.1f} mph · %{theta:.0f}°<br>%{customdata[1]}<extra></extra>"))
    fig.update_layout(polar=dict(sector=[-90, 90], bgcolor="rgba(0,0,0,0)", domain=dict(x=[0, 1], y=[.02, .98]),
                                 radialaxis=dict(range=[0, 120], tickvals=[60, 120], ticksuffix=" mph", angle=90, tickangle=0, gridcolor=LINE, linecolor=LINE, tickfont=dict(size=10, color=MUTED)),
                                 angularaxis=dict(rotation=0, direction="counterclockwise", tickvals=[-90, -45, 0, 45, 90], ticksuffix="°", gridcolor=LINE, linecolor=LINE, tickfont=dict(size=11, color=MUTED))),
                      legend=dict(orientation="v", x=0, y=.5, xanchor="left", yanchor="middle", font=dict(size=12, color=INK), itemsizing="constant"),
                      margin=dict(l=8, r=8, t=10, b=10))
    return style(fig, 440).update_layout(margin=dict(l=8, r=8, t=10, b=10), legend=dict(orientation="v", x=0, y=.5, xanchor="left", yanchor="middle",
                                                                                       font=dict(size=12, color=INK), itemsizing="constant"))


def share_bars(rows, parts, colors, height=None):
    """Stacked 100% bars. `rows` is [(label, [share for each part])], `parts` and `colors` name and colour the parts, in order."""
    fig = go.Figure()
    for i, (part, color) in enumerate(zip(parts, colors)):
        shares = [r[1][i] for r in rows]
        fig.add_trace(go.Bar(y=[r[0] for r in rows], x=shares, orientation="h", name=part, width=.45, marker=dict(color=color, line=dict(width=2, color=CARD)),
                             text=[f"{v:.0%}" if v >= .07 else "" for v in shares], textposition="inside", insidetextanchor="middle",
                             textfont=dict(size=11, color="#ffffff" if color not in ("#eda100", "#c7c7cc", "#ffc470", "#6cb4ff", "#cfe4ff") else INK),
                             hovertemplate="%{y}<br>" + part + ": %{x:.0%}<extra></extra>"))
    fig.update_layout(barmode="stack", bargap=.45)
    fig.update_xaxes(tickformat=".0%", range=[0, 1], title=None, showgrid=False)
    fig.update_yaxes(autorange="reversed", showgrid=False)
    return style(_legend(fig), height or 90 + 56 * len(rows))


def plain_line(x, y, xtitle, ytitle, color="#007aff", height=320, labels=None):
    """One line with a dot at every point: used for trends over pitch number or inning."""
    fig = go.Figure(go.Scatter(x=x, y=y, mode="lines+markers", line=dict(width=2, color=color), marker=dict(size=8, color=color, line=dict(width=2, color=CARD)),
                               text=labels, hovertemplate="<b>%{y:.1f}</b><br>%{text}<extra></extra>" if labels else "<b>%{y:.1f}</b><extra></extra>"))
    fig.update_xaxes(title=xtitle)
    fig.update_yaxes(title=ytitle)
    return style(fig, height)
