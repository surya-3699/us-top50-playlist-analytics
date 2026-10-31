import numpy as np
import pandas as pd

from top50 import config as C
from top50 import pipeline as P


def _raw(rows):
    cols = C.REQUIRED_COLUMNS
    base = dict(date="01-01-2025", position=1, song="A", artist="X", popularity=80, duration_ms=180000,
                album_type="single", total_tracks=1, is_explicit=False, album_cover_url="u")
    return pd.DataFrame([{**base, **r} for r in rows])[cols]


def test_every_snapshot_has_exactly_50_rows(clean_df):
    assert (clean_df.groupby("date").size() == 50).all()


def test_positions_valid_and_unique_per_day(clean_df):
    assert clean_df["position"].between(1, 50).all()
    assert not clean_df.duplicated(["date", "position"]).any()
    assert not clean_df.duplicated(["date", "track_id"]).any()


def test_known_quality_findings(quality):
    assert quality.rows_raw == 27800 and quality.rows_clean == 27750
    assert quality.multi_snapshot_dates == {"2025-03-01": 2}
    assert quality.missing_calendar_days == ["2025-03-14", "2025-03-25", "2025-07-11", "2025-08-13"]
    assert quality.zero_popularity_rows == 189


def test_zero_popularity_becomes_missing_then_imputed(clean_df):
    assert (clean_df["popularity"].dropna() > 0).all()
    assert clean_df["popularity_imputed"].sum() == 189 - 21


def test_extra_snapshot_on_same_date_is_dropped():
    rows = [dict(position=i, song=f"S{i}") for i in range(1, 4)] + [dict(position=i, song=f"T{i}") for i in range(1, 4)]
    df, q = P.clean(_raw(rows))
    assert len(df) == 3 and set(df["song"]) == {"S1", "S2", "S3"}
    assert q.rows_dropped_extra_snapshot == 3


def test_invalid_rank_removed():
    df, q = P.clean(_raw([dict(position=1), dict(position=51, song="B"), dict(position=0, song="C")]))
    assert len(df) == 1 and q.invalid_position_rows == 2


def test_zero_popularity_imputed_with_song_median():
    rows = [dict(date="01-01-2025", popularity=0), dict(date="02-01-2025", popularity=80), dict(date="03-01-2025", popularity=90)]
    df, _ = P.clean(_raw(rows))
    assert df.sort_values("date")["popularity"].tolist() == [85.0, 80.0, 90.0]


def test_artist_split_protects_acts():
    assert P.split_artists("Drake & 21 Savage") == ["Drake", "21 Savage"]
    assert P.split_artists("Earth, Wind & Fire & sped up + slowed") == ["Earth, Wind & Fire", "sped up + slowed"]
    assert P.split_artists("Tyler, The Creator") == ["Tyler, The Creator"]


def test_artist_case_variants_merged():
    rows = [dict(date="01-01-2025", artist="mgk"), dict(date="02-01-2025", artist="MGK"), dict(date="03-01-2025", artist="mgk")]
    df, q = P.clean(_raw(rows))
    assert df["artist"].nunique() == 1 and q.artist_name_variants_merged == 1
