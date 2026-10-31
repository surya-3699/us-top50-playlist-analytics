"""Sidebar filter logic for the dashboard (kept out of Streamlit so it is testable)."""
from __future__ import annotations

from typing import Iterable

import pandas as pd


def apply_filters(df: pd.DataFrame, start=None, end=None, rank_range=(1, 50),
                  album_types: Iterable[str] | None = None,
                  artists: Iterable[str] | None = None,
                  tracks: Iterable[str] | None = None,
                  explicit: str = "All") -> pd.DataFrame:
    """Return the rows matching every active filter.

    artists - individual acts; a row matches if ANY credited act is selected
    tracks  - track_id values ("Song — Artist credit")
    explicit - "All" | "Explicit only" | "Non-explicit only"
    """
    m = pd.Series(True, index=df.index)
    if start is not None:
        m &= df["date"] >= pd.Timestamp(start)
    if end is not None:
        m &= df["date"] <= pd.Timestamp(end)
    lo, hi = rank_range
    m &= df["position"].between(lo, hi)
    if album_types is not None:             # empty selection => no rows (explicit user choice)
        m &= df["album_type"].isin(list(album_types))
    if artists:
        sel = set(artists)
        m &= df["artist_list"].map(lambda L: any(a in sel for a in L))
    if tracks:
        m &= df["track_id"].isin(list(tracks))
    if explicit == "Explicit only":
        m &= df["is_explicit"]
    elif explicit == "Non-explicit only":
        m &= ~df["is_explicit"]
    return df[m]
