from top50.filters import apply_filters


def test_date_and_rank_filters(clean_df):
    d = apply_filters(clean_df, "2025-01-01", "2025-01-31", (1, 10))
    assert d["date"].min() >= __import__("pandas").Timestamp("2025-01-01") and d["position"].max() <= 10
    assert len(d) == 31 * 10


def test_artist_filter_matches_any_credit(clean_df):
    d = apply_filters(clean_df, artists=["Kendrick Lamar"])
    assert len(d) > 0 and all("Kendrick Lamar" in L for L in d["artist_list"])
    assert d["artist"].str.contains("&").any()          # collaborations included


def test_album_type_and_explicit(clean_df):
    d = apply_filters(clean_df, album_types=["single"], explicit="Explicit only")
    assert set(d["album_type"]) == {"single"} and d["is_explicit"].all()
    assert apply_filters(clean_df, album_types=[]).empty


def test_no_filters_returns_everything(clean_df):
    assert len(apply_filters(clean_df)) == len(clean_df)
