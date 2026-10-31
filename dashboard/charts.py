"""Plotly figure builders for the dashboard. Each takes plain DataFrames."""
from __future__ import annotations

import numpy as np
import pandas as pd
import plotly.express as px
import plotly.graph_objects as go

BLUE, TEAL, ORANGE, RED, GREY = "#2f5d9e", "#1f9d8a", "#e8833a", "#c8453b", "#8a90a0"
SEQ = px.colors.qualitative.Safe
TEMPLATE = "plotly_white"


def _base(fig, height=380, title=None):
    fig.update_layout(template=TEMPLATE, height=height, margin=dict(l=10, r=10, t=50 if title else 20, b=10),
                      title=title, legend=dict(orientation="h", y=-0.2))
    return fig


# ----------------------------------------------------------------- overview
def popularity_line(daily: pd.DataFrame):
    fig = go.Figure()
    fig.add_trace(go.Scatter(x=daily["date"], y=daily["avg_popularity"], name="Daily average",
                             line=dict(color="#c9d3e6", width=1)))
    fig.add_trace(go.Scatter(x=daily["date"], y=daily["avg_popularity_7d"], name="7-day rolling mean",
                             line=dict(color=BLUE, width=3)))
    fig.update_yaxes(title="Average popularity (chart)")
    return _base(fig, 340, "Popularity Score Trend")


def turnover_bar(daily: pd.DataFrame):
    fig = px.bar(daily, x="date", y="new_entries", color_discrete_sequence=[BLUE])
    fig.update_yaxes(title="New tracks / day")
    return _base(fig, 300, "Daily chart turnover (new entries)")


# ---------------------------------------------------------------- timeline
def bump_chart(df: pd.DataFrame, track_ids: list[str]):
    d = df[df["track_id"].isin(track_ids)]
    fig = px.line(d, x="date", y="position", color="song", color_discrete_sequence=SEQ,
                  hover_data=["artist", "popularity"])
    fig.update_yaxes(title="Chart position", range=[51, 0.5])
    return _base(fig, 430, "Rank trajectories (1 = top)")


def rank_heat(df: pd.DataFrame, track_ids: list[str]):
    d = df[df["track_id"].isin(track_ids)]
    pv = d.pivot_table(index="song", columns="date", values="position", aggfunc="min")
    order = pv.min(axis=1).sort_values().index
    pv = pv.loc[order]
    fig = go.Figure(go.Heatmap(z=pv.values, x=pv.columns, y=pv.index, colorscale="Blues_r",
                               zmin=1, zmax=50, colorbar=dict(title="Position"), hoverongaps=False))
    fig.update_yaxes(autorange="reversed")
    return _base(fig, max(320, 22 * len(pv) + 120), "Rank heatmap (dark = near the top)")


# -------------------------------------------------------------------- songs
def rank_trend(df: pd.DataFrame, track_ids: list[str]):
    d = df[df["track_id"].isin(track_ids)]
    fig = px.line(d, x="date", y="position", color="track_id", color_discrete_sequence=SEQ)
    fig.update_yaxes(range=[51, 0.5], title="Chart position")
    return _base(fig, 400, "Song ranking trend")


def popularity_trend(df: pd.DataFrame, track_ids: list[str], window: int = 7):
    d = df[df["track_id"].isin(track_ids)].sort_values(["track_id", "date"]).copy()
    d["rolling"] = d.groupby("track_id")["popularity"].transform(lambda s: s.rolling(window, min_periods=2).mean())
    fig = px.line(d, x="date", y="rolling", color="track_id", color_discrete_sequence=SEQ)
    fig.update_yaxes(title=f"Popularity ({window}-day rolling mean)")
    return _base(fig, 360, "Popularity trend score")


def longevity_bar(t: pd.DataFrame, n: int = 15):
    d = t.nlargest(n, "days_on_chart").iloc[::-1]
    fig = px.bar(d, x="days_on_chart", y="song", orientation="h", color="avg_rank",
                 color_continuous_scale="Blues_r", hover_data=["artist", "best_rank"])
    fig.update_xaxes(title="Days on chart")
    fig.update_yaxes(title="")
    return _base(fig, 420, f"Top {n} longest-lasting songs")


def peak_vs_longevity(t: pd.DataFrame):
    fig = px.scatter(t, x="days_on_chart", y="best_rank", color="archetype", log_x=True,
                     hover_data=["song", "artist", "avg_rank"], opacity=0.75,
                     color_discrete_sequence=SEQ)
    fig.update_yaxes(range=[51, 0.5], title="Best rank achieved")
    fig.update_xaxes(title="Days on chart (log)")
    return _base(fig, 420, "Peak rank vs longevity")


def volatility_scatter(t: pd.DataFrame):
    d = t.dropna(subset=["rank_volatility"])
    fig = px.scatter(d, x="avg_rank", y="rank_volatility", size="days_on_chart", color="archetype",
                     hover_data=["song", "artist"], opacity=0.7, color_discrete_sequence=SEQ)
    fig.update_xaxes(title="Average rank (lower = better)")
    fig.update_yaxes(title="Rank Volatility Index")
    return _base(fig, 400, "Stability vs performance")


# ------------------------------------------------------------------ artists
def artist_bar(a: pd.DataFrame, n: int = 15):
    d = a.head(n).iloc[::-1]
    fig = px.bar(d, x="artist_dominance_index", y="artist", orientation="h", color="unique_songs",
                 color_continuous_scale="Teal", hover_data=["chart_appearances", "days_present", "avg_rank"])
    fig.update_xaxes(title="Artist Dominance Index (% of chart points)")
    fig.update_yaxes(title="")
    return _base(fig, 460, f"Artist dominance leaderboard (top {n})")


def artist_share_over_time(df: pd.DataFrame, a: pd.DataFrame, k: int = 8):
    top = list(a.head(k)["artist"])
    d = df[["date", "position", "artist_list", "n_artists"]].copy()
    d["pts"] = (51 - d["position"]) / d["n_artists"]
    d = d.explode("artist_list").rename(columns={"artist_list": "act"})
    d["month"] = d["date"].dt.to_period("M").dt.to_timestamp()
    tot = d.groupby("month")["pts"].sum()
    m = d[d["act"].isin(top)].groupby(["month", "act"])["pts"].sum().reset_index()
    m["share"] = m["pts"] / m["month"].map(tot) * 100
    fig = px.area(m, x="month", y="share", color="act", color_discrete_sequence=SEQ)
    fig.update_yaxes(title="Monthly chart share (%)")
    return _base(fig, 380, "Artist dominance over time")


def depth_presence(a: pd.DataFrame, n: int = 40):
    d = a.head(n)
    fig = px.scatter(d, x="unique_songs", y="chart_appearances", size="artist_dominance_index", text="artist",
                     color="avg_rank", color_continuous_scale="Viridis_r")
    fig.update_traces(textposition="top center", textfont_size=9)
    fig.update_xaxes(title="Unique songs charted")
    fig.update_yaxes(title="Chart appearances (song-days)")
    return _base(fig, 440, "Catalogue depth vs chart durability")


# --------------------------------------------------------------- popularity
def pop_rank_heat(df: pd.DataFrame):
    d = df.dropna(subset=["popularity"])
    fig = px.density_heatmap(d, x="position", y="popularity", nbinsx=25, nbinsy=25, color_continuous_scale="Blues")
    fig.update_xaxes(title="Chart position")
    fig.update_yaxes(title="Popularity")
    return _base(fig, 400, "Popularity vs rank (density)")


def pop_rank_scatter(df: pd.DataFrame, n: int = 4000):
    d = df.dropna(subset=["popularity"])
    d = d.sample(min(n, len(d)), random_state=42)
    fig = px.scatter(d, x="position", y="popularity", color="is_explicit", opacity=0.45,
                     hover_data=["song", "artist", "date"], color_discrete_sequence=[BLUE, ORANGE])
    fig.update_xaxes(title="Chart position")
    return _base(fig, 400, "Popularity vs rank (sample)")


def tier_box(df: pd.DataFrame):
    d = df.dropna(subset=["popularity"])
    fig = px.box(d, x="tier", y="popularity", color="tier", points=False,
                 category_orders={"tier": ["Top 10", "Top 11-20", "Top 21-50"]},
                 color_discrete_sequence=[BLUE, "#6b8fc4", "#b7c7e2"])
    fig.update_layout(showlegend=False)
    fig.update_yaxes(title="Popularity")
    fig.update_xaxes(title="")
    return _base(fig, 380, "Popularity by chart tier")


def ramp_line(ramp: pd.DataFrame):
    fig = px.line(ramp.reset_index(), x="age", y="mean", color_discrete_sequence=[TEAL])
    fig.update_xaxes(title="Days since chart entry")
    fig.update_yaxes(title="Mean popularity")
    return _base(fig, 360, "Popularity ramp after entry")


# ------------------------------------------------------------------ content
def group_box(t: pd.DataFrame, group_col: str, metric: str, labels: dict | None = None, title: str = ""):
    d = t.copy()
    if labels:
        d[group_col] = d[group_col].map(labels)
    fig = px.box(d, x=group_col, y=metric, color=group_col, points=False,
                 color_discrete_sequence=[ORANGE, "#9ec5d8", TEAL])
    fig.update_layout(showlegend=False)
    fig.update_xaxes(title="")
    if metric == "avg_rank":
        fig.update_yaxes(autorange="reversed")
    return _base(fig, 330, title)


def share_line(daily: pd.DataFrame, col: str, title: str, color: str = ORANGE):
    d = daily.copy()
    d[col] = d[col] * 100
    fig = px.line(d, x="date", y=col, color_discrete_sequence=[color])
    fig.update_yaxes(title="% of chart slots")
    return _base(fig, 320, title)


def band_bar(table: pd.DataFrame, y: str, title: str, ytitle: str):
    d = table.reset_index()
    xcol = d.columns[0]
    d[xcol] = d[xcol].astype(str)
    fig = px.bar(d, x=xcol, y=y, color_discrete_sequence=[BLUE], text_auto=".1f")
    fig.update_xaxes(title="")
    fig.update_yaxes(title=ytitle)
    return _base(fig, 320, title)
