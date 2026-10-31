"""Step 2 - Feature engineering: track, artist and daily-level metrics."""
from __future__ import annotations

import numpy as np
import pandas as pd
from scipy import stats

from . import config as C


def add_snapshot_index(df: pd.DataFrame) -> pd.DataFrame:
    """Index each *available* snapshot 0..N-1. Used so that a missing calendar
    day does not split a track's run in two."""
    dates = np.sort(df["date"].unique())
    idx = {d: i for i, d in enumerate(dates)}
    out = df.copy()
    out["snap_i"] = out["date"].map(idx).astype(int)
    return out


def _runs(snap_idx: np.ndarray) -> int:
    """Number of contiguous appearance segments (re-entries = runs - 1)."""
    s = np.sort(snap_idx)
    return int(1 + (np.diff(s) > 1).sum()) if len(s) else 0


def _slope(x: np.ndarray, y: np.ndarray) -> float:
    if len(x) < 3 or np.isnan(y).all():
        return np.nan
    m = ~np.isnan(y)
    if m.sum() < 3 or np.ptp(x[m]) == 0:
        return np.nan
    return float(stats.linregress(x[m], y[m]).slope)


def track_metrics(df: pd.DataFrame) -> pd.DataFrame:
    """One row per track (song + artist credit)."""
    d = add_snapshot_index(df).sort_values(["track_id", "date"])
    first_day, last_day = d["date"].min(), d["date"].max()
    rows = []
    for tid, g in d.groupby("track_id", sort=False):
        pos = g["position"].to_numpy()
        pop = g["popularity"].to_numpy(dtype=float)
        dates = g["date"].to_numpy()
        n = len(g)
        best = pos.min()
        peak_date = g.loc[g["position"].idxmin(), "date"]       # first date at best rank
        days_to_peak = (peak_date - g["date"].iloc[0]).days
        x = (g["date"] - g["date"].iloc[0]).dt.days.to_numpy(dtype=float)
        r = g.iloc[0]
        rows.append({
            "track_id": tid, "song": r["song"], "artist": r["artist"],
            "lead_artist": r["lead_artist"], "is_collab": r["is_collab"],
            "days_on_chart": n,
            "first_date": g["date"].iloc[0], "last_date": g["date"].iloc[-1],
            "span_days": (g["date"].iloc[-1] - g["date"].iloc[0]).days + 1,
            "avg_rank": pos.mean(), "median_rank": float(np.median(pos)),
            "best_rank": best, "worst_rank": pos.max(),
            "rank_volatility": pos.std(ddof=1) if n >= C.MIN_DAYS_FOR_VOLATILITY else np.nan,
            "avg_popularity": np.nanmean(pop) if not np.isnan(pop).all() else np.nan,
            "popularity_std": np.nanstd(pop, ddof=1) if n >= C.MIN_DAYS_FOR_VOLATILITY and (~np.isnan(pop)).sum() > 1 else np.nan,
            "popularity_slope_per_day": _slope(x, pop) if n >= C.MIN_DAYS_FOR_TREND else np.nan,
            "entry_rank": pos[0], "exit_rank": pos[-1],
            "days_to_peak": days_to_peak, "peak_date": peak_date,
            "top10_days": int((pos <= 10).sum()), "top20_days": int((pos <= 20).sum()),
            "days_at_number1": int((pos == 1).sum()),
            "runs": _runs(g["snap_i"].to_numpy()),
            "left_censored": g["date"].iloc[0] == first_day,
            "right_censored": g["date"].iloc[-1] == last_day,
            "album_key": r["album_cover_url"],
            "is_explicit": bool(r["is_explicit"]), "album_type": r["album_type"],
            "total_tracks": int(r["total_tracks"]), "duration_min": r["duration_min"],
        })
    t = pd.DataFrame(rows)
    t["reentries"] = t["runs"] - 1
    t["fill_ratio"] = t["days_on_chart"] / t["span_days"]
    t["archetype"] = t.apply(_archetype, axis=1)
    return t


def _archetype(r) -> str:
    """Transparent rule-based lifecycle segmentation (descriptive, not a model)."""
    if r["days_on_chart"] >= C.LONG_RUN_DAYS and r["avg_rank"] <= 25:
        return "Evergreen Hit"
    if r["days_on_chart"] >= C.LONG_RUN_DAYS:
        return "Long-run Catalog"
    if r["best_rank"] <= 10 and r["days_on_chart"] >= 14:
        return "Top-10 Hit"
    if r["best_rank"] <= 10:
        return "Flash Peak"
    if r["days_on_chart"] <= 7:
        return "Brief Visitor"
    return "Chart Regular"


ARCHETYPE_ORDER = ["Evergreen Hit", "Long-run Catalog", "Top-10 Hit",
                   "Chart Regular", "Flash Peak", "Brief Visitor"]


def artist_metrics(df: pd.DataFrame) -> pd.DataFrame:
    """One row per individual act. Collaborations give *full credit* to every
    credited act for appearance counts; the Artist Dominance Index uses
    fractional credit so that shares add up to 100%."""
    d = df[["date", "position", "track_id", "artist_list", "n_artists"]].copy()
    d["points"] = (C.CHART_SIZE + 1 - d["position"]).astype(float)
    d = d.explode("artist_list").rename(columns={"artist_list": "act"})
    d["frac_points"] = d["points"] / d["n_artists"]
    total_points = d["frac_points"].sum()
    g = d.groupby("act")
    a = pd.DataFrame({
        "unique_songs": g["track_id"].nunique(),
        "chart_appearances": g.size(),                    # song-days
        "days_present": g["date"].nunique(),              # days with >=1 song
        "avg_rank": g["position"].mean(),
        "best_rank": g["position"].min(),
        "top10_appearances": g["position"].apply(lambda s: int((s <= 10).sum())),
        "chart_points": g["frac_points"].sum(),
    })
    a["artist_dominance_index"] = 100 * a["chart_points"] / total_points
    n_days = df["date"].nunique()
    a["avg_slots_per_day"] = a["chart_appearances"] / n_days
    a["presence_rate"] = a["days_present"] / n_days
    return a.reset_index().rename(columns={"act": "artist"}).sort_values(
        "artist_dominance_index", ascending=False).reset_index(drop=True)


def daily_metrics(df: pd.DataFrame) -> pd.DataFrame:
    """One row per snapshot: engagement, composition and churn."""
    d = add_snapshot_index(df)
    keys = d.groupby("snap_i")["track_id"].apply(set)
    dates = d.groupby("snap_i")["date"].first()
    pivot = d.pivot(index="snap_i", columns="position", values="track_id")
    rows = []
    for i in keys.index:
        cur = keys[i]
        if i - 1 in keys.index and (dates[i] - dates[i - 1]).days == 1:
            prev = keys[i - 1]
            new = len(cur - prev)
            exited = len(prev - cur)
            overlap = len(cur & prev) / len(cur | prev)
            stale = bool((pivot.loc[i] == pivot.loc[i - 1]).all())
        else:
            new = exited = overlap = np.nan          # previous day unavailable
            stale = False
        rows.append({"snap_i": i, "date": dates[i], "new_entries": new, "exits": exited,
                     "overlap_prev": overlap, "is_stale": stale})
    out = pd.DataFrame(rows)
    agg = d.groupby("date").agg(
        avg_popularity=("popularity", "mean"),
        median_popularity=("popularity", "median"),
        
        explicit_share=("is_explicit", "mean"),
        single_share=("album_type", lambda s: (s == "single").mean()),
        collab_share=("is_collab", "mean"),
        avg_duration_min=("duration_min", "mean"),
        unique_artists=("lead_artist", "nunique"),
        top_artist_slots=("lead_artist", lambda s: s.value_counts().iloc[0]),
    ).reset_index()
    top10 = d[d["position"] <= 10].groupby("date")["popularity"].mean().rename("top10_avg_popularity")
    out = out.merge(agg, on="date").merge(top10, on="date")
    out["is_refresh_event"] = out["overlap_prev"] < 0.5      # >half of the chart replaced overnight
    out["churn_rate"] = out["new_entries"] / C.CHART_SIZE
    for c in ("avg_popularity", "explicit_share"):
        out[f"{c}_7d"] = out[c].rolling(C.ROLLING_WINDOW, min_periods=3).mean()
    return out


def rank_movements(df: pd.DataFrame, daily: pd.DataFrame | None = None) -> pd.DataFrame:
    """Day-over-day position change for tracks on two consecutive calendar days.
    delta > 0 means the track climbed (moved to a better position). Stale
    snapshots (identical to the previous day) are excluded so that data-refresh
    gaps do not masquerade as rank stability."""
    d = df[["date", "track_id", "position"]].sort_values(["track_id", "date"]).copy()
    d["prev_pos"] = d.groupby("track_id")["position"].shift()
    d["gap"] = d.groupby("track_id")["date"].diff().dt.days
    m = d[d["gap"] == 1].copy()
    if daily is not None:
        stale = set(daily.loc[daily["is_stale"], "date"])
        m = m[~m["date"].isin(stale)]
    m["delta"] = m["prev_pos"] - m["position"]
    return m[["date", "track_id", "prev_pos", "position", "delta"]]
