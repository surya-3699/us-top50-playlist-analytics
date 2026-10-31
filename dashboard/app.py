"""US Top 50 Playlist Performance & Song Popularity Trend Analysis - Streamlit app.

Run:  streamlit run dashboard/app.py
"""
from __future__ import annotations

import sys
import warnings
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
for p in (ROOT / "src", ROOT / "dashboard"):
    if str(p) not in sys.path:
        sys.path.insert(0, str(p))
warnings.filterwarnings("ignore")

import pandas as pd
import streamlit as st

import charts as ch
from top50 import analysis as A
from top50 import features as F
from top50 import pipeline as P
from top50.filters import apply_filters

st.set_page_config(page_title="US Top 50 Playlist Analytics", page_icon="🎵", layout="wide")


# ---------------------------------------------------------------- helpers
def show(fig):
    """Version-tolerant plotly render (Streamlit renamed use_container_width)."""
    try:
        st.plotly_chart(fig, width="stretch")
    except Exception:
        st.plotly_chart(fig, use_container_width=True)


def table(df, **kw):
    try:
        st.dataframe(df, hide_index=True, width="stretch", **kw)
    except Exception:
        st.dataframe(df, hide_index=True, use_container_width=True, **kw)


def pct(x, d=1):
    return "n/a" if x is None or pd.isna(x) else f"{x * 100:.{d}f}%"


def num(x, d=1):
    return "n/a" if x is None or pd.isna(x) else f"{x:,.{d}f}"


# ------------------------------------------------------------------- data
@st.cache_data(show_spinner="Loading and validating playlist data…")
def load_base():
    df, q = P.build()
    return df, q.to_dict()


@st.cache_data(show_spinner="Computing metrics for this view…")
def compute_view(start, end, rank_lo, rank_hi, album_types, artists, tracks, explicit):
    base, _ = load_base()
    df = apply_filters(base, start, end, (rank_lo, rank_hi), album_types, artists, tracks, explicit)
    if df.empty:
        return None
    t = F.track_metrics(df)
    a = F.artist_metrics(df)
    daily = F.daily_metrics(df)
    mv = F.rank_movements(df, daily)
    out = {"df": df, "tracks": t, "artists": a, "daily": daily, "moves": mv}
    try:
        out["content"] = A.content_analytics(df, t)
    except Exception:
        out["content"] = None            # too little data for the group tests
    try:
        out["pop"] = A.popularity_analytics(df, t)
    except Exception:
        out["pop"] = None
    return out


base, quality = load_base()
all_acts = sorted({x for L in base["artist_list"] for x in L})
dmin, dmax = base["date"].min().date(), base["date"].max().date()

# ---------------------------------------------------------------- sidebar
st.sidebar.title("🎛️ Filters")
rng = st.sidebar.date_input("Date range", value=(dmin, dmax), min_value=dmin, max_value=dmax)
start, end = (rng[0], rng[1]) if isinstance(rng, (tuple, list)) and len(rng) == 2 else (dmin, dmax)
rank_lo, rank_hi = st.sidebar.slider("Rank range", 1, 50, (1, 50))
album_types = st.sidebar.multiselect("Album type", ["album", "single", "compilation"],
                                     default=["album", "single", "compilation"])
explicit = st.sidebar.radio("Content", ["All", "Explicit only", "Non-explicit only"])
sel_artists = st.sidebar.multiselect("Artist(s)", all_acts, placeholder="All artists")
song_pool = base if not sel_artists else apply_filters(base, artists=sel_artists)
song_options = sorted(song_pool["track_id"].unique())
sel_tracks = st.sidebar.multiselect("Song(s)", song_options, placeholder="All songs")
st.sidebar.caption("All metrics are recomputed on the filtered view. Rank-range filters trim each track's history, "
                   "so Days on Chart then counts days *inside* that range.")

view = compute_view(start, end, rank_lo, rank_hi, tuple(album_types), tuple(sel_artists),
                    tuple(sel_tracks), explicit)
st.title("🎵 US Top 50 Playlist Performance & Song Popularity Trends")
st.caption(f"Atlantic Recording Corporation · historical playlist analytics · "
           f"{quality['date_min']} → {quality['date_max']} · {quality['snapshots']} daily snapshots")
if view is None:
    st.warning("No rows match the current filters. Widen the date or rank range, or clear artist/song filters.")
    st.stop()

df, t, a, daily, mv = view["df"], view["tracks"], view["artists"], view["daily"], view["moves"]

tabs = st.tabs(["📊 Overview", "🗓️ Playlist Timeline", "🎶 Song Trends", "🎤 Artist Dominance",
                "📈 Popularity vs Rank", "🧪 Content Attributes", "📘 Insights & Data Quality"])

# --------------------------------------------------------------- overview
with tabs[0]:
    c = st.columns(6)
    c[0].metric("Snapshots", f"{df['date'].nunique():,}")
    c[1].metric("Unique songs", f"{t.shape[0]:,}")
    c[2].metric("Days on Chart (median)", num(t["days_on_chart"].median(), 0),
                help=f"Mean {num(t['days_on_chart'].mean())}; max {int(t['days_on_chart'].max())}")
    c[3].metric("Average Rank", num(df["position"].mean()))
    c[4].metric("Rank Volatility (median)", num(t["rank_volatility"].median()),
                help="Std. deviation of daily position, tracks with ≥7 days")
    c[5].metric("Explicit Share", pct(df["is_explicit"].mean()))
    c = st.columns(4)
    top_artist = a.iloc[0]
    c[0].metric("#1 Artist (Dominance Index)", top_artist["artist"], f"{top_artist['artist_dominance_index']:.1f}% of chart points")
    first30, last30 = daily["avg_popularity"].head(30).mean(), daily["avg_popularity"].tail(30).mean()
    c[1].metric("Popularity Trend (last 30d vs first 30d)", num(last30), f"{last30 - first30:+.1f}")
    c[2].metric("Median new songs / day", num(daily["new_entries"].median(), 0))
    c[3].metric("Songs ≥90 days on chart", pct((t["days_on_chart"] >= 90).mean()))
    show(ch.popularity_line(daily))
    show(ch.turnover_bar(daily))
    st.download_button("⬇️ Download filtered rows (CSV)",
                       df.drop(columns=["artist_list"]).to_csv(index=False).encode("utf-8"),
                       file_name="top50_filtered.csv", mime="text/csv")

# ----------------------------------------------------------- timeline tab
with tabs[1]:
    st.subheader("Playlist timeline explorer")
    dates = sorted(df["date"].dt.date.unique())
    pick = st.select_slider("Snapshot date", options=dates, value=dates[-1])
    day = df[df["date"].dt.date == pick].sort_values("position").copy()
    prev_dates = [d for d in dates if d < pick]
    if prev_dates and (pd.Timestamp(pick) - pd.Timestamp(prev_dates[-1])).days == 1:
        prev = df[df["date"].dt.date == prev_dates[-1]].set_index("track_id")["position"]
        day["move"] = day["track_id"].map(prev).sub(day["position"])
        day["move"] = day["move"].map(lambda v: "NEW" if pd.isna(v) else (f"▲{int(v)}" if v > 0 else (f"▼{int(-v)}" if v < 0 else "–")))
    else:
        day["move"] = "–"
    cols = ["position", "move", "song", "artist", "popularity", "duration_min", "album_type", "is_explicit"]
    cfg = {}
    try:
        cfg = {"cover": st.column_config.ImageColumn("Cover", width="small"),
               "duration_min": st.column_config.NumberColumn("Min", format="%.2f"),
               "popularity": st.column_config.ProgressColumn("Popularity", min_value=0, max_value=100, format="%d")}
        cols = ["position", "move", "cover", "song", "artist", "popularity", "duration_min", "album_type", "is_explicit"]
        day["cover"] = day["album_cover_url"]
    except Exception:
        cfg = {}
    table(day[cols], column_config=cfg)
    st.markdown("##### Rank trajectories")
    k = st.slider("Trace the songs that were in the Top … on the selected day", 3, 15, 8)
    trace = day.head(k)["track_id"].tolist()
    win = st.slider("Window around the date (days)", 14, 180, 60)
    w = df[(df["date"] >= pd.Timestamp(pick) - pd.Timedelta(days=win)) &
           (df["date"] <= pd.Timestamp(pick) + pd.Timedelta(days=win))]
    show(ch.bump_chart(w, trace))
    show(ch.rank_heat(w, trace))

# -------------------------------------------------------------- song tab
with tabs[2]:
    st.subheader("Song ranking & popularity trends")
    default = t.nlargest(5, "days_on_chart")["track_id"].tolist()
    chosen = st.multiselect("Songs to compare", sorted(t["track_id"]), default=default, max_selections=12)
    if chosen:
        l, r = st.columns(2)
        with l:
            show(ch.rank_trend(df, chosen))
        with r:
            show(ch.popularity_trend(df, chosen))
    l, r = st.columns(2)
    with l:
        n = st.slider("Longest-lasting songs to show", 5, 30, 15)
        show(ch.longevity_bar(t, n))
    with r:
        show(ch.peak_vs_longevity(t))
    show(ch.volatility_scatter(t))
    st.markdown("##### Song scorecard")
    sc = t[["song", "artist", "days_on_chart", "avg_rank", "best_rank", "rank_volatility", "avg_popularity",
            "top10_days", "archetype"]].sort_values("days_on_chart", ascending=False)
    table(sc, column_config={"avg_rank": st.column_config.NumberColumn(format="%.1f"),
                             "rank_volatility": st.column_config.NumberColumn(format="%.1f"),
                             "avg_popularity": st.column_config.NumberColumn(format="%.1f")})
    with st.expander("Fast risers & slow decliners"):
        try:
            risers, decl, _, _ = A.risers_and_decliners(df, t, 12)
            l, r = st.columns(2)
            l.markdown("**Fast risers** - biggest gain from entry position within 7 days")
            with l:
                table(risers[["song", "artist", "entry_rank", "rank_after_7d_best", "gain_in_7d"]] if len(risers) else risers)
            r.markdown("**Slow decliners** - ≥30 days of gradual slide after peak")
            with r:
                table(decl[["song", "artist", "peak_rank", "final_rank", "days_after_peak"]] if len(decl) else decl)
        except Exception as e:     # pragma: no cover - tiny filtered views
            st.info(f"Not enough data in this view ({e}).")
    st.caption("Archetypes: Evergreen Hit ≥90d & avg rank ≤25 · Long-run Catalog ≥90d · Top-10 Hit peak ≤10 & ≥14d · "
               "Flash Peak peak ≤10 & <14d · Brief Visitor ≤7d · Chart Regular otherwise.")

# ------------------------------------------------------------ artists tab
with tabs[3]:
    st.subheader("Artist dominance leaderboard")
    n = st.slider("Artists to show", 5, 30, 15)
    l, r = st.columns([1.1, 1])
    with l:
        show(ch.artist_bar(a, n))
    with r:
        show(ch.depth_presence(a, max(n, 20)))
    show(ch.artist_share_over_time(df, a, min(8, len(a))))
    lb = a.head(n)[["artist", "artist_dominance_index", "unique_songs", "chart_appearances", "days_present",
                    "presence_rate", "avg_rank", "best_rank", "top10_appearances"]].copy()
    lb["presence_rate"] = lb["presence_rate"] * 100
    table(lb, column_config={"artist_dominance_index": st.column_config.NumberColumn("Dominance %", format="%.2f"),
                             "presence_rate": st.column_config.NumberColumn("Days present (%)", format="%.0f"),
                             "avg_rank": st.column_config.NumberColumn(format="%.1f")})
    st.caption("**Artist Dominance Index** = share of all chart points (a #1 slot earns 50 points, #50 earns 1). "
               "Collaborations split points equally between credited acts, so shares sum to 100%. "
               "Appearance counts give full credit to every credited act.")

# ---------------------------------------------------------- popularity tab
with tabs[4]:
    st.subheader("Popularity vs rank")
    pp = view["pop"]
    if pp is None:
        st.info("Not enough data in this view for popularity statistics.")
    else:
        rc = pp["row_corr"]
        c = st.columns(4)
        c[0].metric("Spearman ρ (position vs popularity)", num(rc["rho"], 2),
                    help="Negative = better-ranked (lower number) songs have higher popularity")
        c[1].metric("Mean daily ρ", num(pp["per_day_corr_mean"], 2))
        c[2].metric("Popularity: Top 10", num(pp["tier_table"]["mean"].get("Top 10", float("nan"))))
        c[3].metric("Popularity: Top 21-50", num(pp["tier_table"]["mean"].get("Top 21-50", float("nan"))))
        l, r = st.columns(2)
        with l:
            show(ch.pop_rank_heat(df))
        with r:
            show(ch.tier_box(df))
        l, r = st.columns(2)
        with l:
            show(ch.pop_rank_scatter(df))
        with r:
            if len(pp["ramp"]):
                show(ch.ramp_line(pp["ramp"]))
        sv = pp["volatility_vs_pop_std"]
        st.caption(f"Popularity stability vs chart volatility (track level): Spearman ρ = {num(sv['rho'], 2)} "
                   f"(n = {sv['n']}). Popularity scores lag chart entry, so new songs start lower and converge.")

# ------------------------------------------------------------ content tab
with tabs[5]:
    st.subheader("Content attribute analysis")
    cc = view["content"]
    if cc is None:
        st.info("Not enough data in this view for group comparisons.")
    else:
        st.markdown("#### Explicit vs non-explicit")
        c = st.columns(3)
        c[0].metric("Explicit share of slots", pct(cc["explicit_row_share"]))
        c[1].metric("Explicit share of Top 10", pct(cc["explicit_top10_share"]))
        c[2].metric("Explicit share of tracks", pct(cc["explicit_track_share"]))
        lab = {True: "Explicit", False: "Non-explicit"}
        c = st.columns(3)
        for col, (m, ttl) in zip(c, [("avg_popularity", "Average popularity"), ("avg_rank", "Average rank"),
                                      ("days_on_chart", "Days on chart")]):
            with col:
                show(ch.group_box(t, "is_explicit", m, lab, ttl))
        show(ch.share_line(daily, "explicit_share_7d", "Explicit share over time (7-day mean)"))
        if len(cc["explicit_cmp"]):
            table(cc["explicit_cmp"][["metric", "explicit_median", "clean_median", "cliffs_delta", "p_value"]])
        st.markdown("#### Single vs album track")
        tt = t[t["album_type"].isin(["single", "album"])]
        if tt["album_type"].nunique() == 2:
            c = st.columns(3)
            for col, (m, ttl) in zip(c, [("avg_popularity", "Average popularity"), ("avg_rank", "Average rank"),
                                          ("days_on_chart", "Days on chart")]):
                with col:
                    show(ch.group_box(tt, "album_type", m, {"single": "Single", "album": "Album track"}, ttl))
            if len(cc["album_cmp"]):
                table(cc["album_cmp"][["metric", "single_median", "album_median", "cliffs_delta", "p_value"]])
        else:
            st.info("Both singles and album tracks are needed for this comparison.")
        st.markdown("#### Duration & album size")
        l, r = st.columns(2)
        with l:
            show(ch.band_bar(cc["duration_table"], "mean_avg_pop", "Mean popularity by duration band", "Popularity"))
            show(ch.band_bar(cc["duration_table"], "median_days", "Median days on chart by duration band", "Days"))
        with r:
            show(ch.band_bar(cc["album_size_table"], "mean_avg_pop", "Mean popularity by album size", "Popularity"))
            show(ch.band_bar(cc["album_size_table"], "median_days", "Median days on chart by album size", "Days"))
        dc = cc["duration_corr"]
        st.caption("Spearman ρ of song duration vs: " + " · ".join(
            f"{k.replace('_', ' ')} {num(v['rho'], 2)}" for k, v in dc.items()) +
            ". Track-level tests use Mann-Whitney U with Cliff's δ effect size (|δ|<0.15 negligible, <0.33 small).")

# ---------------------------------------------------------- insights tab
with tabs[6]:
    st.subheader("Key insights (full dataset)")
    st.markdown("""
- **Chart life is extremely skewed.** More than half of all songs stay ≤7 days, while ~9% last ≥90 days and
  generate a disproportionate share of Top-10 slot-days.
- **Songs debut near their peak and decay.** ~69% peak on their entry day; the median exit position is 43.
- **Artist concentration is moderate but real.** The top 10 acts hold ~41% of all chart points, and 57% of acts chart a single song.
- **Popularity tracks rank only moderately** (Spearman ρ ≈ −0.25) and lags new releases: it climbs from ~72 on debut day to ~88 by day 14 and ~90 by day 30.
- **Explicit content is not a performance lever** - ~48% of slots, essentially equal average rank and popularity.
- **Singles outlast album tracks** (median 13 vs 6 days) but do not reach better peaks.
- **Duration has a negligible effect** on popularity; very long tracks (>5 min) rarely become evergreen.
""")
    st.caption("Insights above describe the *full* dataset; every other tab responds to the sidebar filters. "
               "See the research paper for the full statistical treatment.")
    st.subheader("Data validation report")
    st.json(quality)
    st.markdown("""
**Treatments applied:** dd-mm-YYYY dates parsed · rank range validated 1-50 · a second full snapshot on 2025-03-01 removed
(first snapshot kept) · 4 calendar days missing (not interpolated) · 189 zero-popularity rows treated as API gaps and filled
with each song's median popularity (21 rows for 19 songs remain unknown) · artist names whitespace/case standardised ·
collaborations split on " & " (protected: Earth, Wind & Fire, etc.) · 58 stale snapshots flagged and excluded from
rank-movement statistics · 28 Dec 2024 flagged as a structural break (chart overlap with prior day ≈ 1%).
""")
