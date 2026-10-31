import numpy as np
import pandas as pd

from top50 import analysis as A
from top50 import features as F


def test_track_metrics_match_manual_calculation(clean_df, results):
    t = results["tracks"].set_index("track_id")
    tid = "Stick Season \u2014 Noah Kahan"
    g = clean_df[clean_df["track_id"] == tid]
    r = t.loc[tid]
    assert r["days_on_chart"] == g["date"].nunique()
    assert np.isclose(r["avg_rank"], g["position"].mean())
    assert r["best_rank"] == g["position"].min()
    assert np.isclose(r["rank_volatility"], g["position"].std(ddof=1))


def test_days_on_chart_sum_equals_rows(clean_df, results):
    assert results["tracks"]["days_on_chart"].sum() == len(clean_df)


def test_runs_counts_reentries():
    d = pd.DataFrame({"date": pd.to_datetime(["2025-01-01", "2025-01-02", "2025-01-05", "2025-01-06"]),
                      "track_id": ["a"] * 4, "position": [1, 2, 3, 4]})
    d["snap_i"] = [0, 1, 2, 3]
    # snapshots 0-1 and 2-3 are consecutive in *available* snapshots -> one run (gap days are missing data)
    assert F._runs(d["snap_i"].to_numpy()) == 1
    assert F._runs(np.array([0, 1, 5, 6])) == 2


def test_artist_dominance_shares_sum_to_100(results):
    assert np.isclose(results["artists"]["artist_dominance_index"].sum(), 100)


def test_collaboration_points_split_equally():
    d = pd.DataFrame({"date": pd.to_datetime(["2025-01-01"] * 2), "position": [1, 2],
                      "track_id": ["s1", "s2"], "artist_list": [["A", "B"], ["A"]], "n_artists": [2, 1]})
    a = F.artist_metrics(d).set_index("artist")
    assert np.isclose(a.loc["A", "chart_points"], 25 + 49) and np.isclose(a.loc["B", "chart_points"], 25)


def test_stale_days_excluded_from_movements(clean_df, results):
    daily = results["daily"]
    stale = set(daily.loc[daily["is_stale"], "date"])
    assert stale and not set(results["moves"]["date"]) & stale


def test_movement_delta_sign():
    d = pd.DataFrame({"date": pd.to_datetime(["2025-01-01", "2025-01-02"]), "track_id": ["a", "a"], "position": [10, 4]})
    assert F.rank_movements(d)["delta"].iloc[0] == 6        # climbed six places


def test_cliffs_delta_extremes():
    assert A.cliffs_delta([5, 6, 7], [1, 2, 3]) == 1.0
    assert A.cliffs_delta([1, 2, 3], [5, 6, 7]) == -1.0
    assert abs(A.cliffs_delta([1, 2, 3], [1, 2, 3])) < 1e-9


def test_headline_results_are_stable(results):
    assert results["song"]["median_days"] == 7
    assert 0.08 < results["song"]["share_ge90"] < 0.09
    assert -0.30 < results["popularity"]["row_corr"]["rho"] < -0.20
    assert results["artists"].iloc[0]["artist"] == "Taylor Swift"
    assert abs(results["content"]["explicit_row_share"] - 0.479) < 0.005


def test_archetypes_partition_all_tracks(results):
    assert results["archetypes"].sum() == len(results["tracks"])


def test_robustness_conclusions_hold(results):
    tb = results["robustness"]["table"].set_index("Metric")
    full, ex = tb.loc["Spearman rho: position vs popularity"]
    assert full < 0 and ex < 0
    full, ex = tb.loc["Cliff's delta single vs album: days on chart"]
    assert full > 0.1 and ex > 0.1
