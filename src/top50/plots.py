"""Static, publication-quality figures (matplotlib) for the research paper."""
from __future__ import annotations

from pathlib import Path

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import matplotlib.dates as mdates
import numpy as np
import pandas as pd

from . import config as C
from . import features as F

INK, GREY, BLUE, TEAL, ORANGE, RED, GREEN = "#1b1f2a", "#8a90a0", "#2f5d9e", "#1f9d8a", "#e8833a", "#c8453b", "#4c9a4a"
ARCH_COLORS = {"Evergreen Hit": "#1f9d8a", "Long-run Catalog": "#5aa7c9", "Top-10 Hit": "#2f5d9e",
               "Chart Regular": "#9aa3b5", "Flash Peak": "#e8833a", "Brief Visitor": "#d9d9d9"}


def _style():
    plt.rcParams.update({
        "figure.dpi": 130, "savefig.dpi": 170, "font.size": 9.5, "axes.titlesize": 11.5,
        "axes.titleweight": "bold", "axes.labelcolor": INK, "text.color": INK,
        "axes.edgecolor": "#c9cdd6", "axes.spines.top": False, "axes.spines.right": False,
        "axes.grid": True, "grid.color": "#eceef3", "grid.linewidth": 0.8, "axes.axisbelow": True,
        "legend.frameon": False, "font.family": "DejaVu Sans",
    })


def _logx(ax):
    """Readable day ticks on a log x-axis."""
    from matplotlib.ticker import FixedLocator, FuncFormatter, NullLocator
    ticks = [1, 3, 7, 14, 30, 90, 180, 365]
    ax.xaxis.set_major_locator(FixedLocator(ticks))
    ax.xaxis.set_minor_locator(NullLocator())
    ax.xaxis.set_major_formatter(FuncFormatter(lambda v, _: f"{int(v)}"))


def _save(fig, name: str, out: Path) -> Path:
    out.mkdir(parents=True, exist_ok=True)
    p = out / f"{name}.png"
    fig.savefig(p, bbox_inches="tight", facecolor="white")
    plt.close(fig)
    return p


def make_all(df: pd.DataFrame, R: dict, out: Path = C.FIG_DIR) -> dict[str, Path]:
    _style()
    t, a, daily, mv = R["tracks"], R["artists"], R["daily"], R["moves"]
    figs: dict[str, Path] = {}

    # 1 ── chart-level popularity and explicit share over time
    fig, ax = plt.subplots(2, 1, figsize=(9, 5.4), sharex=True)
    ax[0].plot(daily["date"], daily["avg_popularity"], color="#c9d3e6", lw=0.9, label="Daily average")
    ax[0].plot(daily["date"], daily["avg_popularity_7d"], color=BLUE, lw=2, label="7-day rolling mean")
    ax[0].set_ylabel("Avg popularity (Top 50)")
    ax[0].set_title("Chart-level popularity trend and content mix over time")
    ax[0].legend(loc="lower right", ncol=2)
    ax[1].plot(daily["date"], daily["explicit_share"] * 100, color="#f0d2b8", lw=0.9)
    ax[1].plot(daily["date"], daily["explicit_share_7d"] * 100, color=ORANGE, lw=2)
    ax[1].set_ylabel("Explicit share (%)")
    for e in daily.loc[daily["is_refresh_event"], "date"]:
        ax[0].axvline(e, color=RED, alpha=0.15, lw=1)
    ax[1].xaxis.set_major_formatter(mdates.DateFormatter("%b %Y"))
    ax[0].text(0.01, 0.06, "red lines = high-turnover days (>50% of the chart replaced overnight)",
               transform=ax[0].transAxes, fontsize=7.5, color=RED)
    figs["01_popularity_explicit_timeline"] = _save(fig, "01_popularity_explicit_timeline", out)

    # 2 ── longevity distribution
    fig, ax = plt.subplots(1, 2, figsize=(9, 3.6))
    ax[0].hist(t["days_on_chart"], bins=np.arange(0, 400, 7), color=BLUE, edgecolor="white")
    ax[0].set_yscale("log"); ax[0].set_xlabel("Days on chart"); ax[0].set_ylabel("Tracks (log scale)")
    ax[0].set_title("Most tracks are short-lived")
    s = np.sort(t["days_on_chart"].to_numpy())
    ax[1].plot(s, 1 - np.arange(len(s)) / len(s), color=TEAL, lw=2)
    ax[1].set_xscale("log"); _logx(ax[1]); ax[1].set_xlabel("Days on chart (log)"); ax[1].set_ylabel("Share of tracks lasting ≥ x days")
    for x, lab in [(7, "7d"), (30, "30d"), (90, "90d")]:
        y = (t["days_on_chart"] >= x).mean()
        ax[1].scatter([x], [y], color=ORANGE, zorder=5)
        ax[1].annotate(f"{lab}: {y:.0%}", (x, y), textcoords="offset points", xytext=(6, 5), fontsize=8.5)
    ax[1].set_title("Survival curve of chart life")
    figs["02_longevity"] = _save(fig, "02_longevity", out)

    # 3 ── peak rank vs longevity
    fig, ax = plt.subplots(figsize=(7.6, 4.8))
    for arch in F.ARCHETYPE_ORDER:
        g = t[t["archetype"] == arch]
        ax.scatter(g["days_on_chart"], g["best_rank"], s=14 + 0.15 * g["days_on_chart"].clip(upper=300),
                   color=ARCH_COLORS[arch], alpha=0.75, label=f"{arch} ({len(g)})", edgecolor="white", lw=0.3)
    ax.set_xscale("log"); _logx(ax); ax.set_ylim(51, 0.3)
    ax.set_xlabel("Days on chart (log)"); ax.set_ylabel("Best rank achieved (1 = top)")
    ax.set_title("Peak rank vs longevity: reaching #1 does not guarantee staying")
    ax.legend(loc="lower right", fontsize=8, markerscale=0.8)
    figs["03_peak_vs_longevity"] = _save(fig, "03_peak_vs_longevity", out)

    # 4 ── volatility
    v = t.dropna(subset=["rank_volatility"])
    fig, ax = plt.subplots(1, 2, figsize=(9, 3.7))
    ax[0].hist(v["rank_volatility"], bins=30, color=BLUE, edgecolor="white")
    ax[0].axvline(v["rank_volatility"].median(), color=ORANGE, lw=2)
    ax[0].set_xlabel("Rank Volatility Index (std of position)"); ax[0].set_ylabel("Tracks")
    ax[0].set_title(f"Volatility (median {v['rank_volatility'].median():.1f})")
    sc = ax[1].scatter(v["days_on_chart"], v["rank_volatility"], c=v["avg_rank"], cmap="viridis_r", s=18, alpha=0.8)
    ax[1].set_xscale("log"); _logx(ax[1]); ax[1].set_xlabel("Days on chart (log)"); ax[1].set_ylabel("Rank volatility")
    ax[1].set_title("Volatility vs longevity")
    cb = fig.colorbar(sc, ax=ax[1]); cb.set_label("Average rank")
    figs["04_volatility"] = _save(fig, "04_volatility", out)

    # 5 ── entry vs exit
    full = t[~t["left_censored"] & ~t["right_censored"]]
    fig, ax = plt.subplots(1, 2, figsize=(9, 3.6))
    bins = np.arange(0.5, 51.5, 5)
    ax[0].hist(full["entry_rank"], bins=bins, alpha=0.8, color=TEAL, label="Entry position")
    ax[0].hist(full["exit_rank"], bins=bins, alpha=0.7, color=ORANGE, label="Last position before exit")
    ax[0].set_xlabel("Chart position"); ax[0].set_ylabel("Tracks"); ax[0].legend()
    ax[0].set_title("Entry vs exit position")
    ax[1].hist(mv["delta"].clip(-25, 25), bins=np.arange(-25.5, 26.5, 1), color=BLUE, edgecolor="white")
    ax[1].set_yscale("log"); ax[1].set_xlabel("Day-over-day move (+ = climbs)"); ax[1].set_ylabel("Track-days (log)")
    ax[1].set_title("Day-over-day rank moves")
    figs["05_entry_exit_movement"] = _save(fig, "05_entry_exit_movement", out)

    # 6 ── artist dominance
    top = a.head(15).iloc[::-1]
    fig, ax = plt.subplots(1, 2, figsize=(9.6, 4.8), gridspec_kw={"width_ratios": [1.3, 1]})
    ax[0].barh(top["artist"], top["artist_dominance_index"], color=BLUE)
    for y, (v_, n) in enumerate(zip(top["artist_dominance_index"], top["unique_songs"])):
        ax[0].text(v_ + 0.1, y, f"{v_:.1f}%  ({n} songs)", va="center", fontsize=8)
    ax[0].set_xlabel("Artist Dominance Index (% of all chart points)")
    ax[0].set_title("Top 15 acts by chart share"); ax[0].set_xlim(0, top["artist_dominance_index"].max() * 1.35)
    ms = R["artist"]["monthly_share_top5"] * 100
    for col in ms.columns:
        ax[1].plot(ms.index, ms[col], lw=1.8, label=col)
    ax[1].set_ylabel("Monthly chart share (%)"); ax[1].set_title("Top-5 acts: share by month")
    ax[1].legend(fontsize=7.5, ncol=1); ax[1].xaxis.set_major_formatter(mdates.DateFormatter("%b %y"))
    plt.setp(ax[1].get_xticklabels(), rotation=45, ha="right")
    figs["06_artist_dominance"] = _save(fig, "06_artist_dominance", out)

    # 7 ── catalogue depth vs presence
    fig, ax = plt.subplots(figsize=(7.2, 4.6))
    g = a.head(40)
    ax.scatter(g["unique_songs"], g["chart_appearances"], s=40, color=BLUE, alpha=0.8)
    for _, r in a.head(10).iterrows():
        ax.annotate(r["artist"], (r["unique_songs"], r["chart_appearances"]), fontsize=7.5,
                    xytext=(4, 3), textcoords="offset points")
    ax.set_xlabel("Unique songs charted"); ax.set_ylabel("Total chart appearances (song-days)")
    ax.set_title("Depth vs durability: few songs can outweigh a big catalogue")
    figs["07_artist_depth_vs_presence"] = _save(fig, "07_artist_depth_vs_presence", out)

    # 8 ── popularity vs position
    dd = df.dropna(subset=["popularity"])
    fig, ax = plt.subplots(1, 2, figsize=(9.6, 4.0))
    hb = ax[0].hexbin(dd["position"], dd["popularity"], gridsize=(25, 22), cmap="Blues", mincnt=1, bins="log")
    med = dd.groupby("position")["popularity"].median()
    ax[0].plot(med.index, med.values, color=ORANGE, lw=2, label="Median popularity")
    ax[0].set_xlabel("Chart position"); ax[0].set_ylabel("Popularity score"); ax[0].legend(loc="lower right")
    rho = R["popularity"]["row_corr"]["rho"]
    ax[0].set_title(f"Popularity vs position (ρ = {rho:.2f})")
    tiers = [dd.loc[dd["tier"] == k, "popularity"] for k, _, _ in C.TIERS]
    bp = ax[1].boxplot(tiers, labels=[k for k, _, _ in C.TIERS], patch_artist=True, showfliers=False,
                       medianprops={"color": ORANGE, "lw": 2})
    for patch, c in zip(bp["boxes"], ["#2f5d9e", "#6b8fc4", "#b7c7e2"]):
        patch.set_facecolor(c)
    ax[1].set_ylabel("Popularity score"); ax[1].set_title("Popularity by chart tier")
    figs["08_popularity_vs_rank"] = _save(fig, "08_popularity_vs_rank", out)

    # 9 ── popularity ramp + stability
    ramp = R["popularity"]["ramp"]
    fig, ax = plt.subplots(1, 2, figsize=(9.4, 3.8))
    ax[0].plot(ramp.index, ramp["mean"], color=TEAL, lw=2.2)
    ax[0].set_xlabel("Days since chart entry"); ax[0].set_ylabel("Mean popularity")
    ax[0].set_title("Popularity ramp after entry")
    ax[1].scatter(v["rank_volatility"], v["popularity_std"], s=14, alpha=0.5, color=BLUE)
    r = R["popularity"]["volatility_vs_pop_std"]["rho"]
    ax[1].set_xlabel("Rank volatility (std)"); ax[1].set_ylabel("Popularity std")
    ax[1].set_title(f"Pop. std vs rank std (ρ = {r:.2f})")
    figs["09_popularity_ramp_stability"] = _save(fig, "09_popularity_ramp_stability", out)

    # 10 ── explicit vs clean
    c = R["content"]
    fig, ax = plt.subplots(1, 3, figsize=(10, 3.7))
    for i, (m, ttl) in enumerate([("avg_popularity", "Average popularity"), ("avg_rank", "Average rank (lower = better)"),
                                   ("days_on_chart", "Days on chart")]):
        data = [t.loc[t["is_explicit"], m].dropna(), t.loc[~t["is_explicit"], m].dropna()]
        bp = ax[i].boxplot(data, labels=["Explicit", "Non-explicit"], patch_artist=True, showfliers=False,
                           medianprops={"color": INK, "lw": 1.8})
        bp["boxes"][0].set_facecolor(ORANGE); bp["boxes"][1].set_facecolor("#9ec5d8")
        ax[i].set_title(ttl, fontsize=10)
    fig.suptitle(f"Explicit vs non-explicit (track level; explicit = {c['explicit_row_share']:.0%} of chart slots)",
                 fontweight="bold", y=1.02)
    figs["10_explicit_panel"] = _save(fig, "10_explicit_panel", out)

    # 11 ── single vs album
    tt = t[t["album_type"].isin(["single", "album"])]
    fig, ax = plt.subplots(1, 3, figsize=(10, 3.7))
    for i, (m, ttl) in enumerate([("avg_popularity", "Average popularity"), ("avg_rank", "Average rank (lower = better)"),
                                   ("days_on_chart", "Days on chart")]):
        data = [tt.loc[tt["album_type"] == "single", m].dropna(), tt.loc[tt["album_type"] == "album", m].dropna()]
        bp = ax[i].boxplot(data, labels=["Single", "Album track"], patch_artist=True, showfliers=False,
                           medianprops={"color": INK, "lw": 1.8})
        bp["boxes"][0].set_facecolor(TEAL); bp["boxes"][1].set_facecolor("#b7c7e2")
        ax[i].set_title(ttl, fontsize=10)
    fig.suptitle("Single vs album tracks (track level)", fontweight="bold", y=1.02)
    figs["11_album_type_panel"] = _save(fig, "11_album_type_panel", out)

    # 12 ── duration and album size
    dt, st = c["duration_table"], c["album_size_table"]
    fig, ax = plt.subplots(1, 3, figsize=(10.4, 3.8))
    ax[0].bar(dt.index.astype(str), dt["tracks"], color=BLUE); ax[0].set_title("Tracks by duration band")
    ax[0].set_ylabel("Tracks"); plt.setp(ax[0].get_xticklabels(), rotation=25, ha="right")
    ax[1].bar(dt.index.astype(str), dt["pct_ge90"] * 100, color=TEAL)
    ax[1].set_title("% of tracks lasting ≥90 days"); plt.setp(ax[1].get_xticklabels(), rotation=25, ha="right")
    ax[2].bar(st.index.astype(str), st["mean_avg_pop"], color=ORANGE)
    ax[2].set_ylim(70, 90); ax[2].set_title("Mean popularity by album size")
    plt.setp(ax[2].get_xticklabels(), rotation=25, ha="right")
    figs["12_duration_albumsize"] = _save(fig, "12_duration_albumsize", out)

    # 13 ── archetypes
    ar = R["archetypes"]
    fig, ax = plt.subplots(1, 2, figsize=(9.6, 3.8), gridspec_kw={"width_ratios": [1, 1.2]})
    ax[0].barh(ar.index[::-1], ar.values[::-1], color=[ARCH_COLORS[k] for k in ar.index[::-1]])
    for y, n in enumerate(ar.values[::-1]):
        ax[0].text(n + 5, y, f"{n}  ({n / ar.sum():.0%})", va="center", fontsize=8.5)
    ax[0].set_xlim(0, ar.max() * 1.3); ax[0].set_title("Track lifecycle archetypes")
    prof = R["archetype_profile"]
    ax[1].bar(prof.index, prof["median_days"], color=[ARCH_COLORS[k] for k in prof.index])
    ax[1].set_yscale("log"); ax[1].set_ylabel("Median days on chart (log)")
    plt.setp(ax[1].get_xticklabels(), rotation=30, ha="right"); ax[1].set_title("Median chart life by archetype")
    figs["13_archetypes"] = _save(fig, "13_archetypes", out)

    # 14 ── correlation heatmap
    cols = ["days_on_chart", "avg_rank", "best_rank", "rank_volatility", "avg_popularity", "popularity_std",
            "duration_min", "total_tracks", "top10_days"]
    cm = t[cols].corr(method="spearman")
    fig, ax = plt.subplots(figsize=(6.6, 5.4))
    im = ax.imshow(cm, cmap="RdBu_r", vmin=-1, vmax=1)
    ax.set_xticks(range(len(cols))); ax.set_yticks(range(len(cols)))
    nice = [c_.replace("_", " ") for c_ in cols]
    ax.set_xticklabels(nice, rotation=40, ha="right"); ax.set_yticklabels(nice)
    for i in range(len(cols)):
        for j in range(len(cols)):
            ax.text(j, i, f"{cm.iloc[i, j]:.2f}", ha="center", va="center", fontsize=7,
                    color="white" if abs(cm.iloc[i, j]) > 0.55 else INK)
    ax.grid(False); fig.colorbar(im, ax=ax, shrink=0.8)
    ax.set_title("Spearman correlation of track-level metrics")
    figs["14_correlation_heatmap"] = _save(fig, "14_correlation_heatmap", out)

    # 15 ── churn timeline
    fig, ax = plt.subplots(figsize=(9, 3.2))
    ax.bar(daily["date"], daily["new_entries"], color=BLUE, width=1.0)
    ax.set_ylabel("New tracks per day"); ax.set_title("Daily chart turnover (new entries)")
    ax.xaxis.set_major_formatter(mdates.DateFormatter("%b %Y"))
    top3 = daily.nlargest(3, "new_entries")
    for _, r in top3.iterrows():
        ax.annotate(f"{r['date']:%d %b %y}: {int(r['new_entries'])}", (r["date"], r["new_entries"]), fontsize=7.5,
                    xytext=(5, -2), textcoords="offset points")
    figs["15_turnover"] = _save(fig, "15_turnover", out)
    return figs
