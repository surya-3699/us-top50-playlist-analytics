"""Steps 3-8 - Analyses required by the brief. Pure functions, no plotting."""
from __future__ import annotations

import numpy as np
import pandas as pd
from scipy import stats

from . import config as C
from . import features as F


# ------------------------------------------------------------ stat helpers
def cliffs_delta(a, b) -> float:
    """Rank-biserial effect size from Mann-Whitney (-1..1); >0 means a > b."""
    a, b = np.asarray(a, float), np.asarray(b, float)
    a, b = a[~np.isnan(a)], b[~np.isnan(b)]
    if len(a) == 0 or len(b) == 0:
        return np.nan
    u = stats.mannwhitneyu(a, b, alternative="two-sided").statistic
    return float(2 * u / (len(a) * len(b)) - 1)


def compare_groups(t: pd.DataFrame, mask: pd.Series, metrics: list[str],
                   label_a: str, label_b: str) -> pd.DataFrame:
    """Track-level two-group comparison (Mann-Whitney U + Cliff's delta)."""
    rows = []
    for m in metrics:
        a, b = t.loc[mask, m].dropna(), t.loc[~mask, m].dropna()
        if len(a) < 3 or len(b) < 3:
            continue
        p = stats.mannwhitneyu(a, b, alternative="two-sided").pvalue
        rows.append({"metric": m, f"{label_a}_median": a.median(), f"{label_b}_median": b.median(),
                     f"{label_a}_mean": a.mean(), f"{label_b}_mean": b.mean(),
                     "n_a": len(a), "n_b": len(b),
                     "cliffs_delta": cliffs_delta(a, b), "p_value": p})
    return pd.DataFrame(rows)


def spearman(x, y) -> dict:
    d = pd.DataFrame({"x": x, "y": y}).dropna()
    if len(d) < 5:
        return {"rho": np.nan, "p": np.nan, "n": len(d)}
    r = stats.spearmanr(d["x"], d["y"])
    return {"rho": float(r.statistic), "p": float(r.pvalue), "n": int(len(d))}


# ------------------------------------------------------- 1. ranking analysis
def rank_distribution(df: pd.DataFrame) -> dict:
    """Daily rank distribution: how concentrated are the Top-N slots?"""
    t10 = df[df["position"] <= 10]
    per_track_t10 = t10.groupby("track_id").size().sort_values(ascending=False)
    total = per_track_t10.sum()
    return {
        "top10_unique_tracks": int(per_track_t10.size),
        "top10_slot_days": int(total),
        "top10_share_of_top5pct_tracks": float(per_track_t10.head(max(1, int(0.05 * per_track_t10.size))).sum() / total),
        "no1_unique_tracks": int(df[df["position"] == 1]["track_id"].nunique()),
        "no1_longest_streak_days": _longest_no1(df),
    }


def _longest_no1(df: pd.DataFrame) -> dict:
    n1 = df[df["position"] == 1].sort_values("date")[["date", "track_id"]].reset_index(drop=True)
    grp = (n1["track_id"] != n1["track_id"].shift()).cumsum()
    runs = n1.groupby(grp).agg(track=("track_id", "first"), start=("date", "min"), end=("date", "max"), n=("date", "size"))
    best = runs.sort_values("n", ascending=False).iloc[0]
    return {"track": best["track"], "days": int(best["n"]),
            "start": str(best["start"].date()), "end": str(best["end"].date())}


def movement_summary(mv: pd.DataFrame) -> dict:
    d = mv["delta"]
    return {
        "n_moves": int(len(d)),
        "share_unchanged": float((d == 0).mean()),
        "share_within_1": float((d.abs() <= 1).mean()),
        "share_within_3": float((d.abs() <= 3).mean()),
        "share_jump_10_plus": float((d.abs() >= 10).mean()),
        "median_abs_move": float(d.abs().median()),
        "mean_abs_move": float(d.abs().mean()),
        "p95_abs_move": float(d.abs().quantile(0.95)),
        "share_climbs": float((d > 0).mean()), "share_falls": float((d < 0).mean()),
    }


def entry_exit(t: pd.DataFrame) -> dict:
    """Entry vs exit behaviour on tracks whose full life is observed
    (excludes tracks already on the chart on day 1 / still there on the last day)."""
    full = t[~t["left_censored"] & ~t["right_censored"]]
    ent = full["entry_rank"]
    ext = full["exit_rank"]
    return {
        "tracks_complete_life": int(len(full)),
        "entry_median": float(ent.median()), "exit_median": float(ext.median()),
        "entry_share_below_30": float((ent > 30).mean()),
        "exit_share_below_30": float((ext > 30).mean()),
        "entry_share_top10": float((ent <= 10).mean()),
        "exit_share_top10": float((ext <= 10).mean()),
        "entry_at_50": float((ent == 50).mean()), "exit_at_50": float((ext == 50).mean()),
        "median_days_to_peak": float(full["days_to_peak"].median()),
        "share_peak_on_entry_day": float((full["days_to_peak"] == 0).mean()),
        "share_reentered": float((full["reentries"] > 0).mean()),
        "share_reentered_all": float((t["reentries"] > 0).mean()),
    }


def risers_and_decliners(df: pd.DataFrame, t: pd.DataFrame, n: int = 15):
    """Fast risers: best improvement from entry position to a peak within 7 days
    (tracks observed from entry). Slow decliners: tracks that stay >=30 days
    after their peak and slide gradually (<=0.5 positions/day) by >=15 places."""
    d = F.add_snapshot_index(df).sort_values(["track_id", "date"])
    fr = t[~t["left_censored"]].set_index("track_id")
    rows_r, rows_d = [], []
    for tid, g in d.groupby("track_id"):
        if tid not in fr.index:
            continue
        pos = g["position"].to_numpy()
        dates = g["date"].to_numpy()
        # fast riser
        w = pos[:8]
        gain = int(w[0] - w.min())
        if gain > 0:
            rows_r.append({"track_id": tid, "song": g["song"].iat[0], "artist": g["artist"].iat[0],
                           "entry_rank": int(w[0]), "rank_after_7d_best": int(w.min()),
                           "gain_in_7d": gain, "days_on_chart": len(g)})
        # slow decliner
        k = int(np.argmin(pos))
        post = pos[k:]
        if len(post) >= C.SLOW_DECLINE_MIN_DAYS and post[-1] - post[0] >= 15:
            x = (dates[k:] - dates[k]).astype("timedelta64[D]").astype(float)
            slope = float(stats.linregress(x, post).slope)
            if 0 < slope <= 0.5:
                rows_d.append({"track_id": tid, "song": g["song"].iat[0], "artist": g["artist"].iat[0],
                               "peak_rank": int(pos[k]), "final_rank": int(post[-1]),
                               "days_after_peak": len(post), "decline_per_day": slope})
    risers = pd.DataFrame(rows_r).sort_values(["gain_in_7d", "days_on_chart"], ascending=[False, False])
    decl = pd.DataFrame(rows_d).sort_values("days_after_peak", ascending=False)
    return risers.head(n).reset_index(drop=True), decl.head(n).reset_index(drop=True), len(rows_r), len(rows_d)


# ------------------------------------------------------- 2. song-level
def song_level(t: pd.DataFrame, n: int = 15) -> dict:
    cols = ["song", "artist", "days_on_chart", "avg_rank", "best_rank", "avg_popularity", "rank_volatility"]
    longest = t.nlargest(n, "days_on_chart")[cols]
    pop_min = t[t["days_on_chart"] >= 14]
    top_pop = pop_min.nlargest(n, "avg_popularity")[cols]
    corr_best_days = spearman(t["best_rank"], t["days_on_chart"])
    corr_avg_days = spearman(t["avg_rank"], t["days_on_chart"])
    # quadrants of peak-rank vs longevity
    med_days = t["days_on_chart"].median()
    quad = {
        "Peak top-10 & long-lived (>=90d)": int(((t["best_rank"] <= 10) & (t["days_on_chart"] >= 90)).sum()),
        "Peak top-10 & short-lived (<14d)": int(((t["best_rank"] <= 10) & (t["days_on_chart"] < 14)).sum()),
        "Never top-10 & long-lived (>=90d)": int(((t["best_rank"] > 10) & (t["days_on_chart"] >= 90)).sum()),
        "Never top-10 & short-lived (<14d)": int(((t["best_rank"] > 10) & (t["days_on_chart"] < 14)).sum()),
    }
    return {"longest": longest, "top_popularity": top_pop, "best_vs_days": corr_best_days,
            "avg_vs_days": corr_avg_days, "quadrants": quad, "median_days": float(med_days),
            "mean_days": float(t["days_on_chart"].mean()),
            "share_le7": float((t["days_on_chart"] <= 7).mean()),
            "share_ge90": float((t["days_on_chart"] >= 90).mean()),
            "share_ge180": float((t["days_on_chart"] >= 180).mean())}


# ------------------------------------------------------- 3. artists
def artist_level(a: pd.DataFrame, df: pd.DataFrame) -> dict:
    top5 = a.head(5)
    # concentration over time: share of chart points held by top-5 acts by month
    d = df[["date", "position", "artist_list", "n_artists"]].copy()
    d["pts"] = (C.CHART_SIZE + 1 - d["position"]) / d["n_artists"]
    d = d.explode("artist_list").rename(columns={"artist_list": "act"})
    d["month"] = d["date"].dt.to_period("M").dt.to_timestamp()
    top_acts = list(a.head(5)["artist"])
    monthly = d.groupby(["month", "act"])["pts"].sum().unstack(fill_value=0)
    monthly_share = monthly.div(monthly.sum(axis=1), axis=0)
    lead = df.groupby("lead_artist").size().sort_values(ascending=False)
    hhi = float(((a["chart_points"] / a["chart_points"].sum()) ** 2).sum() * 10000)
    return {
        "n_acts": int(len(a)),
        "top5_share_pct": float(top5["artist_dominance_index"].sum()),
        "top10_share_pct": float(a.head(10)["artist_dominance_index"].sum()),
        "top20_share_pct": float(a.head(20)["artist_dominance_index"].sum()),
        "hhi": hhi,
        "acts_with_one_song": int((a["unique_songs"] == 1).sum()),
        "share_acts_with_one_song": float((a["unique_songs"] == 1).mean()),
        "monthly_share_top5": monthly_share.reindex(columns=top_acts),
        "lead_artist_slot_days_top": lead.head(10),
    }


# ------------------------------------------------------- 4. popularity
def popularity_analytics(df: pd.DataFrame, t: pd.DataFrame) -> dict:
    dd = df.dropna(subset=["popularity"])
    row_corr = spearman(dd["position"], dd["popularity"])
    # per-day correlation between rank and popularity
    per_day = dd.groupby("date").apply(lambda g: stats.spearmanr(g["position"], g["popularity"]).statistic,
                                       include_groups=False)
    tier = dd.groupby("tier", observed=True)["popularity"].agg(["count", "mean", "median", "std", "min"])
    tier["q25"] = dd.groupby("tier", observed=True)["popularity"].quantile(0.25)
    kw = stats.kruskal(*[g["popularity"].values for _, g in dd.groupby("tier", observed=True)])
    # popularity stability vs chart volatility (track-level)
    tv = t.dropna(subset=["rank_volatility", "popularity_std"])
    stab = spearman(tv["rank_volatility"], tv["popularity_std"])
    stab_avg = spearman(t["avg_rank"], t["avg_popularity"])
    # trend: popularity slope vs rank movement
    slope = t.dropna(subset=["popularity_slope_per_day"])
    # share of rows by popularity band
    bands = pd.cut(dd["popularity"], [0, 70, 80, 90, 100], labels=["<=70", "71-80", "81-90", "91-100"])
    # popularity ramp: score by days since a track's chart entry (complete entries only)
    first = t.set_index("track_id")[["first_date", "left_censored"]]
    age = dd.join(first, on="track_id")
    age = age[~age["left_censored"]].copy()
    age["age"] = (age["date"] - age["first_date"]).dt.days
    ramp = age[age["age"] <= 60].groupby("age")["popularity"].agg(["mean", "count"])
    ramp = ramp[ramp["count"] >= 30]
    first3 = age[age["age"] <= 2]["popularity"].mean()
    d8_30 = age[(age["age"] >= 7) & (age["age"] <= 30)]["popularity"].mean()
    return {"ramp": ramp, "ramp_first3": float(first3), "ramp_d7_30": float(d8_30),
            "row_corr": row_corr, "per_day_corr_mean": float(per_day.mean()),
            "per_day_corr_min": float(per_day.min()), "per_day_corr_max": float(per_day.max()),
            "tier_table": tier, "kruskal_tiers": {"H": float(kw.statistic), "p": float(kw.pvalue)},
            "volatility_vs_pop_std": stab, "avg_rank_vs_avg_pop": stab_avg,
            "bands": bands.value_counts(normalize=True).sort_index(),
            "mean_slope": float(slope["popularity_slope_per_day"].mean()),
            "share_rising": float((slope["popularity_slope_per_day"] > 0).mean()),
            "n_slope": int(len(slope))}


# ------------------------------------------------------- 5. content
def content_analytics(df: pd.DataFrame, t: pd.DataFrame) -> dict:
    metrics = ["avg_popularity", "avg_rank", "days_on_chart", "best_rank"]
    out = {}
    out["explicit_row_share"] = float(df["is_explicit"].mean())
    out["explicit_track_share"] = float(t["is_explicit"].mean())
    out["explicit_top10_share"] = float(df.loc[df["position"] <= 10, "is_explicit"].mean())
    out["explicit_by_tier"] = df.groupby("tier", observed=True)["is_explicit"].mean()
    out["explicit_cmp"] = compare_groups(t, t["is_explicit"], metrics, "explicit", "clean")
    out["explicit_row_level"] = df.groupby("is_explicit").agg(
        rows=("position", "size"), avg_rank=("position", "mean"), avg_pop=("popularity", "mean"),
        top10_rows=("position", lambda s: int((s <= 10).sum())))
    # explicit share by artist group
    out["explicit_share_monthly"] = df.groupby(df["date"].dt.to_period("M").dt.to_timestamp())["is_explicit"].mean()

    # single vs album (compilations are too few to compare -> reported descriptively)
    tt = t[t["album_type"].isin(["single", "album"])]
    out["album_type_counts_rows"] = df["album_type"].value_counts()
    out["album_type_counts_tracks"] = t["album_type"].value_counts()
    out["album_cmp"] = compare_groups(tt, tt["album_type"] == "single", metrics, "single", "album")
    out["album_row_share"] = df["album_type"].value_counts(normalize=True)
    out["single_top10_share"] = float((df.loc[df["position"] <= 10, "album_type"] == "single").mean())

    # duration
    out["duration_corr"] = {m: spearman(t["duration_min"], t[m]) for m in metrics}
    tb = t.copy()
    tb["duration_bin"] = pd.cut(tb["duration_min"], C.DURATION_BINS, labels=C.DURATION_LABELS)
    out["duration_table"] = tb.groupby("duration_bin", observed=True).agg(
        tracks=("track_id", "size"), median_days=("days_on_chart", "median"),
        mean_avg_pop=("avg_popularity", "mean"), mean_avg_rank=("avg_rank", "mean"),
        pct_ge90=("days_on_chart", lambda s: (s >= 90).mean()))
    kw = stats.kruskal(*[g["days_on_chart"].values for _, g in tb.groupby("duration_bin", observed=True) if len(g) > 2])
    out["duration_kruskal_days"] = {"H": float(kw.statistic), "p": float(kw.pvalue)}
    out["duration_median"] = float(t["duration_min"].median())
    out["row_duration_vs_pop"] = spearman(df["duration_min"], df["popularity"])
    out["row_duration_vs_pos"] = spearman(df["duration_min"], df["position"])

    # album size
    tb["album_size_bin"] = pd.cut(tb["total_tracks"], C.ALBUM_SIZE_BINS, labels=C.ALBUM_SIZE_LABELS)
    out["album_size_table"] = tb.groupby("album_size_bin", observed=True).agg(
        tracks=("track_id", "size"), median_days=("days_on_chart", "median"),
        mean_avg_pop=("avg_popularity", "mean"), mean_avg_rank=("avg_rank", "mean"),
        top10_tracks=("best_rank", lambda s: int((s <= 10).sum())),
        pct_ge90=("days_on_chart", lambda s: (s >= 90).mean()))
    out["album_size_corr"] = {m: spearman(t["total_tracks"], t[m]) for m in metrics}
    out["collab_cmp"] = compare_groups(t, t["is_collab"], metrics, "collab", "solo")
    out["collab_row_share"] = float(df["is_collab"].mean())
    # confound check: share of single-type tracks that are explicit etc.
    out["explicit_by_album_type"] = tt.groupby("album_type")["is_explicit"].mean()
    return out


def album_drops(t: pd.DataFrame, min_tracks: int = 5) -> dict:
    """Album-drop events: >= min_tracks tracks of one album (cover art id) entering
    on the same day. Uses tracks whose entry is observed (not on day 1)."""
    e = t[~t["left_censored"]]
    ev = e.groupby(["album_key", "first_date"]).agg(n=("track_id", "size"), album=("song", "first"),
                                                     artist=("artist", "first")).reset_index()
    big = ev[ev["n"] >= min_tracks]
    drop_tracks = e.merge(big[["album_key", "first_date"]], on=["album_key", "first_date"])
    other = e[~e["track_id"].isin(drop_tracks["track_id"])]
    return {
        "n_events": int(len(big)),
        "tracks_in_events": int(len(drop_tracks)),
        "share_of_entering_tracks": float(len(drop_tracks) / len(e)),
        "median_days_drop_tracks": float(drop_tracks["days_on_chart"].median()),
        "median_days_other": float(other["days_on_chart"].median()),
        "share_le7_drop": float((drop_tracks["days_on_chart"] <= 7).mean()),
        "share_le7_other": float((other["days_on_chart"] <= 7).mean()),
        "share_top10_entry_drop": float((drop_tracks["entry_rank"] <= 10).mean()),
        "avg_pop_drop": float(drop_tracks["avg_popularity"].mean()),
        "avg_pop_other": float(other["avg_popularity"].mean()),
        "mean_total_tracks_drop": float(drop_tracks["total_tracks"].mean()),
        "mean_total_tracks_other": float(other["total_tracks"].mean()),
        "biggest": big.sort_values("n", ascending=False).head(8)[["artist", "first_date", "n"]],
        "mw_days_p": float(stats.mannwhitneyu(drop_tracks["days_on_chart"], other["days_on_chart"]).pvalue),
    }


def turnover_events(df: pd.DataFrame, daily: pd.DataFrame) -> pd.DataFrame:
    """High-turnover days (>50% of the chart replaced overnight): who drove them?"""
    ev = daily[daily["is_refresh_event"]].copy()
    first_seen = df.groupby("track_id")["date"].transform("min")
    entrants = df[df["date"] == first_seen]
    rows = []
    for _, r in ev.iterrows():
        e = entrants[entrants["date"] == r["date"]]
        top = e["lead_artist"].value_counts()
        zero = int((df.loc[df["date"] == r["date"], "popularity_raw"] == 0).sum())
        rows.append({"date": r["date"], "new_entries": int(r["new_entries"]), "overlap_prev": r["overlap_prev"],
                     "lead_act": top.index[0] if len(top) else "", "lead_act_new_tracks": int(top.iloc[0]) if len(top) else 0,
                     "zero_popularity_rows": zero})
    return pd.DataFrame(rows)


def robustness(df: pd.DataFrame, t: pd.DataFrame, events: pd.DataFrame) -> dict:
    """Re-run headline results without 'takeover' tracks (new entrants on a
    high-turnover day that belong to that day's leading act)."""
    ids = set()
    first_seen = df.groupby("track_id")["date"].transform("min")
    entrants = df[df["date"] == first_seen]
    for _, r in events.iterrows():
        if r["lead_act_new_tracks"] >= 8:
            e = entrants[(entrants["date"] == r["date"]) & (entrants["lead_artist"] == r["lead_act"])]
            ids |= set(e["track_id"])
    d2, t2 = df[~df["track_id"].isin(ids)], t[~t["track_id"].isin(ids)]
    dd, dd2 = df.dropna(subset=["popularity"]), d2.dropna(subset=["popularity"])
    tt, tt2 = t[t["album_type"].isin(["single", "album"])], t2[t2["album_type"].isin(["single", "album"])]
    def cd(x, mask, m): return cliffs_delta(x.loc[mask(x), m], x.loc[~mask(x), m])
    rows = [
        ("Tracks in sample", len(t), len(t2)),
        ("Median days on chart", t["days_on_chart"].median(), t2["days_on_chart"].median()),
        ("Share of tracks lasting <=7 days", (t["days_on_chart"] <= 7).mean(), (t2["days_on_chart"] <= 7).mean()),
        ("Spearman rho: position vs popularity", spearman(dd["position"], dd["popularity"])["rho"],
         spearman(dd2["position"], dd2["popularity"])["rho"]),
        ("Explicit share of chart slots", df["is_explicit"].mean(), d2["is_explicit"].mean()),
        ("Cliff's delta explicit vs clean: avg popularity", cd(t, lambda x: x["is_explicit"], "avg_popularity"),
         cd(t2, lambda x: x["is_explicit"], "avg_popularity")),
        ("Cliff's delta explicit vs clean: days on chart", cd(t, lambda x: x["is_explicit"], "days_on_chart"),
         cd(t2, lambda x: x["is_explicit"], "days_on_chart")),
        ("Cliff's delta single vs album: days on chart", cd(tt, lambda x: x["album_type"] == "single", "days_on_chart"),
         cd(tt2, lambda x: x["album_type"] == "single", "days_on_chart")),
        ("Cliff's delta single vs album: avg popularity", cd(tt, lambda x: x["album_type"] == "single", "avg_popularity"),
         cd(tt2, lambda x: x["album_type"] == "single", "avg_popularity")),
        ("Spearman rho: duration vs avg rank", spearman(t["duration_min"], t["avg_rank"])["rho"],
         spearman(t2["duration_min"], t2["avg_rank"])["rho"]),
        ("Spearman rho: album size vs days on chart", spearman(t["total_tracks"], t["days_on_chart"])["rho"],
         spearman(t2["total_tracks"], t2["days_on_chart"])["rho"]),
        ("Top-10 acts' share of chart points (%)",
         float(F.artist_metrics(df).head(10)["artist_dominance_index"].sum()),
         float(F.artist_metrics(d2).head(10)["artist_dominance_index"].sum())),
    ]
    return {"n_takeover_tracks": len(ids), "table": pd.DataFrame(rows, columns=["Metric", "Full data", "Excl. takeover tracks"])}


# ------------------------------------------------------- 6. KPIs
def kpis(df: pd.DataFrame, t: pd.DataFrame, a: pd.DataFrame, daily: pd.DataFrame) -> dict:
    return {
        "Days on Chart (median / mean / max per track)": [float(t["days_on_chart"].median()),
                                                         float(t["days_on_chart"].mean()),
                                                         int(t["days_on_chart"].max())],
        "Average Rank (mean of track averages)": float(t["avg_rank"].mean()),
        "Rank Volatility Index (median, tracks >=7d)": float(t["rank_volatility"].median()),
        "Popularity Score Trend (first 30d vs last 30d chart avg)": [
            float(daily["avg_popularity"].head(30).mean()), float(daily["avg_popularity"].tail(30).mean())],
        "Artist Dominance Index (top artist %)": [a.iloc[0]["artist"], float(a.iloc[0]["artist_dominance_index"])],
        "Explicit Content Share (rows)": float(df["is_explicit"].mean()),
    }


def run_all(df: pd.DataFrame) -> dict:
    daily = F.daily_metrics(df)
    t = F.track_metrics(df)
    a = F.artist_metrics(df)
    mv = F.rank_movements(df, daily)
    risers, decl, n_r, n_d = risers_and_decliners(df, t)
    R = {
        "daily": daily, "tracks": t, "artists": a, "moves": mv,
        "rank_dist": rank_distribution(df), "movement": movement_summary(mv),
        "entry_exit": entry_exit(t), "risers": risers, "decliners": decl,
        "n_risers_qualifying": n_r, "n_decliners_qualifying": n_d,
        "song": song_level(t), "artist": artist_level(a, df),
        "popularity": popularity_analytics(df, t), "content": content_analytics(df, t),
        "album_drops": album_drops(t),
        "events": turnover_events(df, daily),
        "kpis": kpis(df, t, a, daily),
        "archetypes": t["archetype"].value_counts().reindex(F.ARCHETYPE_ORDER),
        "archetype_profile": t.groupby("archetype").agg(
            tracks=("track_id", "size"), median_days=("days_on_chart", "median"),
            avg_rank=("avg_rank", "mean"), best_rank=("best_rank", "median"),
            avg_pop=("avg_popularity", "mean")).reindex(F.ARCHETYPE_ORDER),
        "daily_summary": {
            "stale_days": int(daily["is_stale"].sum()), "refresh_events": int(daily["is_refresh_event"].sum()),
            "median_new_per_day": float(daily["new_entries"].median()),
            "mean_new_per_day": float(daily["new_entries"].mean()),
            "median_churn": float(daily["churn_rate"].median()),
            "median_new_per_day_excl_events": float(daily.loc[~daily["is_refresh_event"], "new_entries"].median()),
            "mean_new_per_day_excl_events": float(daily.loc[~daily["is_refresh_event"], "new_entries"].mean()),
        },
    }
    R["robustness"] = robustness(df, t, R["events"])
    return R
