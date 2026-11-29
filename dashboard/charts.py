"""Purpose-specific Plotly charts with consistent axes and plain-English labels."""
import numpy as np
import pandas as pd
import plotly.graph_objects as go
import plotly.express as px

from dashboard.ui import ACCENT, INK, MUTED, LINE, GRID, BAD, BLUE, WARN, fmt, rank_color
from dashboard.glossary import METRICS, label, code, direction
from dashboard.metrics import percentile_rank


SYSTEM = "-apple-system, BlinkMacSystemFont, 'SF Pro Text', Inter, 'Segoe UI', sans-serif"
HAIRLINE = "#c7c7cc"


def style(fig, height=370):
    """The one look for every chart: system font, hairline grid, rounded bars, soft hover card, legend above."""
    fig.update_layout(template="plotly_white", height=height, paper_bgcolor="rgba(0,0,0,0)", plot_bgcolor="rgba(0,0,0,0)",
                      font=dict(family=SYSTEM, color=INK, size=12), margin=dict(l=14, r=18, t=30, b=26),
                      legend=dict(orientation="h", y=-.2, x=0, title=None, font=dict(size=12, color=INK)),
                      hoverlabel=dict(bgcolor="rgba(28,28,30,.94)", font=dict(color="#ffffff", family=SYSTEM, size=12), bordercolor="rgba(0,0,0,0)"),
                      colorway=[ACCENT, BAD, BLUE, WARN], hovermode="closest")
    fig.update_xaxes(showgrid=False, zeroline=False, automargin=True, linecolor=LINE, tickfont=dict(color=MUTED, size=11), title_font=dict(color=MUTED, size=12))
    fig.update_yaxes(gridcolor=GRID, gridwidth=1, zeroline=False, automargin=True, tickfont=dict(color=MUTED, size=11), title_font=dict(color=MUTED, size=12))
    fig.update_traces(marker_cornerradius=6, selector=dict(type="bar"))
    return fig


def rank_bars(measures):
    """Rank among peers, one row per measure: a thin track, a bar to the rank, the rank in a dot, and the value beside it.

    `measures` has measure, value (text), rank (0-100, 100 best) and peers. The line at 50 is the average. One diverging
    scale, orange below it and blue above, and the number is always printed, so colour is never the only signal.
    """
    data = measures.dropna(subset=["rank"]).reset_index(drop=True)
    fig = go.Figure()
    if data.empty:
        return style(fig, 120)
    names, rank = list(data["measure"]), data["rank"].to_numpy()
    colors = [rank_color(r) for r in rank]
    thin = .26
    fig.add_shape(type="line", x0=50, x1=50, y0=-.5, y1=len(data) - .5, line=dict(color=HAIRLINE, width=1), layer="below")
    fig.add_trace(go.Bar(y=names, x=[100] * len(data), orientation="h", width=thin, marker=dict(color="rgba(118,118,128,.14)", cornerradius=5), hoverinfo="skip", showlegend=False))
    fig.add_trace(go.Bar(y=names, x=rank, orientation="h", width=thin, marker=dict(color=colors, cornerradius=5), showlegend=False,
                         customdata=np.c_[data["value"], data["peers"]],
                         hovertemplate="<b>%{y}</b> %{customdata[0]}<br>better than %{x:.0f}% of %{customdata[1]} peers<extra></extra>"))
    fig.add_trace(go.Scatter(x=rank, y=names, mode="markers+text", showlegend=False, hoverinfo="skip", text=[f"{r:.0f}" for r in rank],
                             textfont=dict(size=11, color=["#ffffff" if r >= 70 else INK for r in rank]),
                             marker=dict(size=27, color=colors, line=dict(width=2, color="#ffffff"))))
    fig.add_trace(go.Scatter(x=[113] * len(data), y=names, mode="text", text=list(data["value"]), textposition="middle right", showlegend=False,
                             hoverinfo="skip", textfont=dict(size=12, color=INK)))
    fig.update_layout(barmode="overlay", bargap=0)
    fig.update_xaxes(range=[-9, 172], tickvals=[0, 50, 100], title="Rank among peers · 100 is best", showgrid=False, zeroline=False)
    fig.update_yaxes(autorange="reversed", showgrid=False, tickfont=dict(size=12, color=INK))
    return style(fig, 40 + 40 * len(data)).update_layout(margin=dict(t=8, b=44))


SAMPLE_RAMP = [[0, "#cde2fb"], [1, "#104281"]]  # one hue, light to dark: more playing time is darker


def explorer(table, x, y, kind, selected=None, invert_y=False, height=440):
    """One dot per player for any two measures: size and colour are playing time, the lines are the middle of the group.

    `table` is a `player_table`; `x` and `y` are its columns. `invert_y` puts the better end of a lower-is-better measure at the top.
    """
    data = table.dropna(subset=[x, y]).copy()
    size = "PA" if kind == "batting" else "IP"
    data["Exposure"] = data[size].fillna(0).clip(lower=1)
    fig = go.Figure(go.Scatter(
        x=data[x], y=data[y], mode="markers", showlegend=False, customdata=np.c_[data["Player"], data["Team"], data[size]],
        marker=dict(size=np.sqrt(data["Exposure"]) / max(np.sqrt(data["Exposure"].max()), 1) * 22 + 6, color=data["Exposure"], colorscale=SAMPLE_RAMP, opacity=.9,
                    line=dict(width=1.5, color="#ffffff"),
                    colorbar=dict(title=dict(text=size, side="top", font=dict(size=11, color=MUTED)), thickness=8, len=.7, tickfont=dict(size=10, color=MUTED), outlinewidth=0)),
        hovertemplate="<b>%{customdata[0]}</b> · %{customdata[1]}<br>" + code(x) + " %{x:" + axis_format(x) + "}<br>" + code(y) + " %{y:" + axis_format(y) + "}<br>"
                      + size + " %{customdata[2]:.0f}<extra></extra>"))
    if not data.empty:
        fig.add_vline(x=data[x].median(), line_color=INK, line_width=1)
        fig.add_hline(y=data[y].median(), line_color=INK, line_width=1)
    if selected is not None and "player_id" in data:
        p = data[data["player_id"].eq(selected)]
        if not p.empty:
            fig.add_trace(go.Scatter(x=p[x], y=p[y], mode="markers", showlegend=False, hoverinfo="skip",
                                     marker=dict(size=26, color="rgba(0,0,0,0)", line=dict(color=INK, width=2.5))))
    fig.update_xaxes(title=label(x), tickformat=axis_format(x), showgrid=True)
    fig.update_yaxes(title=label(y), tickformat=axis_format(y), **({"autorange": "reversed"} if invert_y else {}))
    return style(fig, height)


def scatter_field(table, kind, selected=None):
    """The default league picture: power against strikeouts for hitters, FIP against strikeout-minus-walk rate for pitchers."""
    if kind == "batting":
        return explorer(table, "K_pct", "ISO", kind, selected)
    return explorer(table, "K_BB_pct", "FIP_est", kind, selected, invert_y=True)


def percentile_bars(line, population, kind):
    """How one player ranks on the headline measures, as `rank_bars`; returns (figure, number of measures)."""
    keys = ["OBP", "ISO", "AVG", "BB_pct", "K_pct"] if kind == "batting" else ["K_pct", "BB_pct", "K_BB_pct", "WHIP", "HR9"]
    rows = []
    for key in keys:
        if key not in population:
            continue
        rank = percentile_rank(population[key], line.get(key, np.nan), direction(key, kind) == "Lower")
        if pd.notna(rank):
            rows.append({"measure": label(key), "value": fmt(line[key], key), "rank": rank, "peers": int(population[key].notna().sum())})
    return rank_bars(pd.DataFrame(rows, columns=["measure", "value", "rank", "peers"])), len(rows)


def trend(rolling, metric, baseline=None, name="Player"):
    fig = go.Figure()
    # One trace per season so the line never bridges the off-season.
    for season, part in rolling.groupby("season", sort=True):
        fig.add_trace(go.Scatter(x=part["game_date"], y=part["value"], mode="lines+markers", name=f"{name} {season}",
                                 line=dict(width=2.5), marker=dict(size=6), connectgaps=False,
                                 customdata=part[["Games in window", "game_pk"]],
                                 hovertemplate="%{x|%d %b %Y}<br>Value: %{y:.3f}<br>Window: %{customdata[0]} games<br>Game ID: %{customdata[1]}<extra></extra>"))
    fig.update_layout(showlegend=rolling["season"].nunique() > 1 if not rolling.empty else False)
    if baseline is not None and pd.notna(baseline):
        fig.add_hline(y=baseline, line_dash="dot", line_color=MUTED, annotation_text="League", annotation_position="top left")
    fig.update_yaxes(title=label(metric), tickformat=".1%" if metric.endswith("pct") else ".3f" if metric in ("OPS","OBP","wOBA","ISO") else ".2f")
    fig.update_xaxes(title="Game date")
    return style(fig, 350)


def date_axis(fig, dates):
    """Evenly spaced games with readable date ticks (no rotated 'date · id' labels)."""
    dates = pd.Series(dates).reset_index(drop=True)
    step = max(1, -(-len(dates) // 10))
    pattern = "%d %b %y" if dates.dt.year.nunique() > 1 else "%d %b"
    ticks = list(range(0, len(dates), step))
    fig.update_xaxes(tickmode="array", tickvals=ticks, ticktext=[dates[i].strftime(pattern) for i in ticks], tickangle=0, title=None)
    return fig


def game_bars(df, column, name):
    data = df.sort_values(["game_date", "game_pk"]).reset_index(drop=True)
    fig = go.Figure(go.Bar(x=list(data.index), y=data[column], marker_color=ACCENT,
                           customdata=data[["game_date", "game_pk"]].assign(game_date=data["game_date"].dt.strftime("%d %b %Y")),
                           hovertemplate="%{customdata[0]} · game %{customdata[1]}<br>" + name + ": %{y}<extra></extra>"))
    fig.update_yaxes(title=name, rangemode="tozero", **({"dtick": 1} if data[column].max() <= 8 else {}))
    return style(date_axis(fig, data["game_date"]), 310)


def split_bars(table, metric):
    fig = px.bar(table, x="Split", y=metric, color_discrete_sequence=[ACCENT], text_auto=".3f" if metric in ("OPS","OBP","wOBA") else ".2f")
    fig.update_xaxes(title=None)
    fig.update_yaxes(title=label(metric))
    return style(fig, 320)


def compare_dots(a, b, names, keys):
    fig = go.Figure()
    for key in keys:
        if pd.notna(a.get(key)) and pd.notna(b.get(key)):
            fig.add_trace(go.Scatter(x=[a[key], b[key]], y=[label(key)]*2, mode="lines", line=dict(color=LINE, width=5), showlegend=False, hoverinfo="skip"))
    for values, name, color in ((a, names[0], ACCENT), (b, names[1], BAD)):
        fig.add_trace(go.Scatter(x=[values.get(k, np.nan) for k in keys], y=[label(k) for k in keys], mode="markers",
                                 marker=dict(color=color,size=12,line=dict(width=1.5,color="#ffffff")), name=name,
                                 hovertemplate="%{y}: %{x:.3f}<extra>" + name + "</extra>"))
    fig.update_yaxes(autorange="reversed", showgrid=False)
    return style(fig, 300)


def axis_format(key):
    pattern = METRICS[key][3] if key in METRICS else ".2f"
    return ".1f" if pattern == "innings" else pattern


def distribution(values, key, mark=None, mark_name=""):
    """Where a group of players sits on one metric, with the middle marked and one player if given."""
    data = pd.to_numeric(values, errors="coerce").dropna()
    counts, edges = np.histogram(data, bins=24) if len(data) else (np.array([]), np.array([0, 1]))
    middles = (edges[:-1] + edges[1:]) / 2
    fig = go.Figure(go.Bar(x=middles, y=counts, width=(edges[1] - edges[0]) * .86, marker=dict(color=ACCENT, cornerradius=5),
                           customdata=np.c_[edges[:-1], edges[1:]], hovertemplate="%{customdata[0]:.3g} to %{customdata[1]:.3g}<br>%{y} players<extra></extra>"))
    if not data.empty:
        fig.add_vline(x=data.median(), line_color=INK, line_width=1.5, annotation_text=f"Middle {fmt(data.median(), key)}",
                      annotation_position="top left", annotation_font=dict(color=INK, size=11))
    if mark is not None and pd.notna(mark):
        fig.add_vline(x=mark, line_color=BAD, line_width=3, annotation_text=mark_name,
                      annotation_position="top right", annotation_font=dict(color=INK, size=11))
    fig.update_xaxes(title=label(key), tickformat=axis_format(key))
    fig.update_yaxes(title="Players")
    return style(fig, 330)


def month_bars(table, key, title, pattern=".2f"):
    fig = go.Figure(go.Bar(x=table["Month"], y=table[key], marker_color=ACCENT, width=.3, cliponaxis=False, textposition="outside",
                           text=[format(v, pattern) if pd.notna(v) else "" for v in table[key]],
                           hovertemplate="%{x}<br>" + title + ": %{text}<extra></extra>"))
    fig.update_xaxes(title=None, type="category")
    fig.update_yaxes(title=title, rangemode="tozero")
    return style(fig, 300)


def month_lines(table, keys):
    fig = go.Figure()
    for key, color in zip(keys, (BAD, BLUE, ACCENT)):
        fig.add_trace(go.Scatter(x=table["Month"], y=table[key], mode="lines+markers", name=label(key),
                                 line=dict(color=color, width=2.5), marker=dict(size=7),
                                 hovertemplate="%{x}<br>" + label(key) + ": %{y:.1%}<extra></extra>"))
    fig.update_xaxes(title=None, type="category")
    fig.update_yaxes(title=None, tickformat=".0%")
    return style(fig, 300)


def team_quadrant(teams):
    """Runs scored and allowed per game for every club. Up and to the right is the strong corner."""
    data = teams.dropna(subset=["RS", "RA", "Games"]).copy()
    data["Scored"], data["Allowed"] = data["RS"] / data["Games"], data["RA"] / data["Games"]
    data = data.sort_values("Scored")
    # Neighbours left to right take turns above and below their dot, so close clubs do not print over each other.
    fig = go.Figure(go.Scatter(
        x=data["Scored"], y=data["Allowed"], mode="markers+text", text=[str(t).split()[-1] for t in data["Team"]],
        textposition=["top center" if i % 2 == 0 else "bottom center" for i in range(len(data))], textfont=dict(size=11, color=MUTED),
        marker=dict(size=15, color=[ACCENT if m >= 0 else BAD for m in data["Margin"]], line=dict(color="#ffffff", width=1.5)),
        customdata=np.stack([data["Team"], data["W"], data["L"]], axis=-1),
        hovertemplate="%{customdata[0]} · %{customdata[1]}–%{customdata[2]}<br>Scores %{x:.2f} a game<br>Allows %{y:.2f} a game<extra></extra>"))
    if not data.empty:
        fig.add_vline(x=data["RS"].sum() / data["Games"].sum(), line_color=HAIRLINE, line_width=1)
        fig.add_hline(y=data["RA"].sum() / data["Games"].sum(), line_color=HAIRLINE, line_width=1)
    fig.update_xaxes(title="Runs scored per game · right is better", tickformat=".1f")
    fig.update_yaxes(title="Runs allowed per game · up is better", tickformat=".1f", autorange="reversed")
    return style(fig, 400)


LEVEL_COLOR = {"ROK": "#8d978f", "CPX": "#8d978f", "A": "#1baf7a", "A+": "#2a78d6", "AA": "#eda100", "AAA": "#eb6834", "MLB": "#6250d6"}  # one colour per level, fixed


def growth_line(rows, key, kind):
    """One measure across a career, a dot per season and level coloured by level, joined in time order, with the move labelled."""
    data = rows.dropna(subset=[key]).reset_index(drop=True)
    labels = [f"{r.Season} {r.Level}" for r in data.itertuples()]
    fig = go.Figure(go.Scatter(x=labels, y=data[key], mode="lines", line=dict(width=2, color=HAIRLINE), hoverinfo="skip", showlegend=False))
    for level in [l for l in LEVEL_COLOR if (data["Level"] == l).any()]:
        part = data[data["Level"] == level]
        fig.add_trace(go.Scatter(x=[f"{r.Season} {r.Level}" for r in part.itertuples()], y=part[key], mode="markers", name=level, marker=dict(size=13, color=LEVEL_COLOR[level], line=dict(width=2, color="#ffffff")),
                                 customdata=np.c_[part["Team"], part.get("PA", part.get("IP"))], hovertemplate="<b>%{y}</b><br>%{x} · %{customdata[0]}<br>%{customdata[1]:.0f} " + ("PA" if kind == "batting" else "IP") + "<extra></extra>"))
    wanted = direction(key, kind)
    for i in range(1, len(data)):
        gap = data[key].iloc[i] - data[key].iloc[i - 1]
        if pd.isna(gap) or fmt(abs(gap), key) == fmt(0, key):
            continue
        good = wanted in ("Higher", "Lower") and (gap > 0) == (wanted == "Higher")
        fig.add_annotation(x=labels[i], y=data[key].iloc[i], text=f"{'+' if gap > 0 else '−'}{fmt(abs(gap), key)}", yshift=20, showarrow=False,
                           font=dict(size=11, color="#0a5bd6" if good else "#b25e00" if wanted in ("Higher", "Lower") else MUTED))
    fig.update_xaxes(title=None, type="category")
    fig.update_yaxes(title=label(key), tickformat=axis_format(key))
    return style(fig, 360)


def season_line(path):
    """One club's wins minus losses after every game."""
    ahead = path.empty or path["Over"].iloc[-1] >= 0
    fig = go.Figure(go.Scatter(
        x=path["Game"], y=path["Over"], mode="lines", line=dict(color=ACCENT if ahead else BAD, width=2.5, shape="hv"),
        fill="tozeroy", fillcolor="rgba(0,122,255,.10)" if ahead else "rgba(255,149,0,.12)",
        customdata=np.stack([path["game_date"].dt.strftime("%d %b %Y"), path["result"], path["opponent_name"].fillna("?")], axis=-1),
        hovertemplate="Game %{x} · %{customdata[0]}<br>%{customdata[1]} vs %{customdata[2]}<br>%{y:+d} against .500<extra></extra>"))
    fig.add_hline(y=0, line_color=HAIRLINE, line_width=1)
    fig.update_xaxes(title="Games played")
    fig.update_yaxes(title="Wins minus losses", tickformat="+d")
    return style(fig, 320)


def load_bars(table, size, rate, league_rate, kind, top=12):
    """Who gets the playing time and what they do with it: bar length is playing time, colour is the rate against the league."""
    data = table.dropna(subset=[size]).nlargest(top, size).iloc[::-1]
    higher = direction(rate, kind) == "Higher"
    colors = [MUTED if pd.isna(v) or pd.isna(league_rate) else ACCENT if (v >= league_rate) == higher else BAD for v in data[rate]]
    fig = go.Figure(go.Bar(y=data["Player"], x=data[size], orientation="h", marker_color=colors, width=.5, cliponaxis=False,
                           text=[fmt(v, rate) for v in data[rate]], textposition="outside",
                           hovertemplate="%{y}<br>" + label(size) + ": %{x:,.0f}<br>" + code(rate) + ": %{text}<extra></extra>"))
    fig.update_xaxes(title=label(size))
    fig.update_yaxes(showgrid=False)
    return style(fig, max(250, 27 * len(data) + 95))


OUT_TYPES = {"batting": [("GO", "Ground"), ("FO", "Fly"), ("LO", "Line"), ("PO", "Pop")],
             "pitching": [("GO", "Ground"), ("FO", "Fly"), ("line_outs", "Line"), ("pop_outs", "Pop")]}


def out_shares(line, kind):
    """Share of outs on balls in play made each way, or None when the source did not record them."""
    counts = [line.get(key, np.nan) for key, _ in OUT_TYPES[kind]]
    total = sum(counts)
    return None if pd.isna(total) or total <= 0 else [c / total for c in counts]


def out_mix(rows, kind):
    """Stacked shares of ground, fly, line and pop outs for each (name, shares) row."""
    fig = go.Figure()
    for index, ((_, name), color) in enumerate(zip(OUT_TYPES[kind], ("#2a78d6", "#1baf7a", "#eb6834", "#eda100"))):  # ground, fly, line, pop
        shares = [share[index] for _, share in rows]
        fig.add_trace(go.Bar(y=[n for n, _ in rows], x=shares, orientation="h", name=name, width=.45, marker=dict(color=color, line=dict(width=2, color="#ffffff")),
                             text=[f"{s:.0%}" if s >= .07 else "" for s in shares], textposition="inside", insidetextanchor="middle",
                             textfont=dict(color=INK if color == "#eda100" else "#ffffff"), hovertemplate="%{y}<br>" + name + " outs: %{x:.0%}<extra></extra>"))
    fig.update_layout(barmode="stack", bargap=0, legend_traceorder="normal")
    fig.update_xaxes(tickformat=".0%", range=[0, 1], title=None)
    fig.update_yaxes(autorange="reversed", showgrid=False)
    return style(fig, 215)
