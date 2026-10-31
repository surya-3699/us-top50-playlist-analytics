"""Step 1 - Data ingestion, validation and cleaning.

Every decision that changes the data is recorded in the returned
``QualityReport`` so nothing is silently dropped or altered.
"""
from __future__ import annotations

import re
import unicodedata
from dataclasses import dataclass, field, asdict
from pathlib import Path

import numpy as np
import pandas as pd

from . import config as C


@dataclass
class QualityReport:
    rows_raw: int = 0
    rows_clean: int = 0
    date_min: str = ""
    date_max: str = ""
    snapshots: int = 0
    calendar_days: int = 0
    missing_calendar_days: list = field(default_factory=list)
    invalid_position_rows: int = 0
    null_cells: dict = field(default_factory=dict)
    multi_snapshot_dates: dict = field(default_factory=dict)   # date -> snapshots found
    rows_dropped_extra_snapshot: int = 0
    duplicate_song_date_rows_dropped: int = 0
    short_snapshots: list = field(default_factory=list)       # dates with < 50 rows
    zero_popularity_rows: int = 0
    zero_popularity_unrecoverable_rows: int = 0
    zero_popularity_tracks_unrecoverable: int = 0
    artist_name_variants_merged: int = 0
    duration_outlier_rows: int = 0
    collaboration_rows: int = 0
    distinct_titles: int = 0
    distinct_tracks: int = 0
    titles_shared_by_multiple_artists: int = 0

    def to_dict(self) -> dict:
        return asdict(self)


# ----------------------------------------------------------------- loading
def load_raw(path: Path | str = C.RAW_CSV) -> pd.DataFrame:
    df = pd.read_csv(path, encoding="utf-8-sig")
    missing = [c for c in C.REQUIRED_COLUMNS if c not in df.columns]
    if missing:
        raise ValueError(f"Dataset is missing required columns: {missing}")
    return df


# ------------------------------------------------------------ name helpers
def _ws(s: str) -> str:
    return re.sub(r"\s+", " ", str(s)).strip()


def split_artists(artist: str) -> list[str]:
    """Split a credit string into individual acts (protects names like
    'Earth, Wind & Fire'). Splits on ' & ' only - commas are part of names
    in this dataset."""
    s = artist
    holders = {}
    for i, act in enumerate(C.PROTECTED_ACTS):
        if act in s:
            token = f"\u0000{i}\u0000"
            holders[token] = act
            s = s.replace(act, token)
    parts = [p.strip() for p in s.split(" & ") if p.strip()]
    out = []
    for p in parts:
        for token, act in holders.items():
            p = p.replace(token, act)
        out.append(p)
    return out or [artist]


def _canonical_artist_map(series: pd.Series) -> dict:
    """Map case/accents-insensitive variants of the same name to the most
    frequent spelling."""
    def norm(x):
        x = unicodedata.normalize("NFKC", x).casefold()
        return re.sub(r"[\u2018\u2019`]", "'", x)

    counts = series.value_counts()
    groups: dict[str, list[str]] = {}
    for name in counts.index:
        groups.setdefault(norm(name), []).append(name)
    mapping = {}
    for names in groups.values():
        best = names[0]           # value_counts is sorted -> most frequent first
        for n in names:
            mapping[n] = best
    return mapping


# ---------------------------------------------------------------- cleaning
def clean(raw: pd.DataFrame) -> tuple[pd.DataFrame, QualityReport]:
    q = QualityReport(rows_raw=len(raw))
    df = raw.copy()
    df["_row"] = np.arange(len(df))            # original file order
    q.null_cells = {c: int(v) for c, v in df.isna().sum().items() if v}

    # --- types & whitespace
    df["date"] = pd.to_datetime(df["date"], format=C.DATE_FORMAT, errors="coerce")
    if df["date"].isna().any():
        raise ValueError("Unparseable dates found; expected dd-mm-YYYY.")
    for col in ("song", "artist"):
        df[col] = df[col].map(_ws)
    df["album_type"] = df["album_type"].astype(str).str.strip().str.lower()
    df["is_explicit"] = df["is_explicit"].astype(str).str.lower().isin(["true", "1"])

    # --- rank range validation (1-50)
    bad = ~df["position"].between(1, C.CHART_SIZE)
    q.invalid_position_rows = int(bad.sum())
    df = df[~bad]

    # --- dates that hold more than one snapshot: keep the FIRST snapshot.
    # A new snapshot starts whenever position stops increasing within a date.
    df = df.sort_values(["date", "_row"])
    prev = df.groupby("date")["position"].shift()
    new_snap = (df["position"] <= prev).fillna(False)
    df["_snap"] = new_snap.groupby(df["date"]).cumsum()
    multi = df.groupby("date")["_snap"].max()
    q.multi_snapshot_dates = {str(d.date()): int(n) + 1 for d, n in multi[multi > 0].items()}
    q.rows_dropped_extra_snapshot = int((df["_snap"] > 0).sum())
    df = df[df["_snap"] == 0].drop(columns="_snap")

    # --- artist standardisation
    mapping = _canonical_artist_map(df["artist"])
    q.artist_name_variants_merged = int(sum(1 for k, v in mapping.items() if k != v))
    df["artist"] = df["artist"].map(mapping)

    # --- duplicate song-date entries (same track twice on one day)
    dup = df.duplicated(["date", "song", "artist"], keep="first")
    q.duplicate_song_date_rows_dropped = int(dup.sum())
    df = df[~dup]

    # --- popularity: 0 is an API gap for a Top-50 track, not a real score
    zero = df["popularity"] <= 0
    q.zero_popularity_rows = int(zero.sum())
    df["popularity_raw"] = df["popularity"]
    df["popularity"] = df["popularity"].astype(float).where(~zero)
    df["track_id"] = df["song"] + " \u2014 " + df["artist"]
    med = df.groupby("track_id")["popularity"].transform("median")
    df["popularity_imputed"] = df["popularity"].isna() & med.notna()
    df["popularity"] = df["popularity"].fillna(med)
    still = df["popularity"].isna()
    q.zero_popularity_unrecoverable_rows = int(still.sum())
    q.zero_popularity_tracks_unrecoverable = int(df.loc[still, "track_id"].nunique())

    # --- derived descriptive columns
    df["duration_min"] = df["duration_ms"] / 60000.0
    q.duration_outlier_rows = int(((df["duration_min"] < 1) | (df["duration_min"] > 8)).sum())
    df["artist_list"] = df["artist"].map(split_artists)
    df["lead_artist"] = df["artist_list"].str[0]
    df["n_artists"] = df["artist_list"].str.len()
    df["is_collab"] = df["n_artists"] > 1
    q.collaboration_rows = int(df["is_collab"].sum())
    df["tier"] = pd.cut(df["position"], [0, 10, 20, 50],
                        labels=[t[0] for t in C.TIERS])
    df["duration_bin"] = pd.cut(df["duration_min"], C.DURATION_BINS,
                                labels=C.DURATION_LABELS)
    df["album_size_bin"] = pd.cut(df["total_tracks"], C.ALBUM_SIZE_BINS,
                                  labels=C.ALBUM_SIZE_LABELS)

    df = df.sort_values(["date", "position"]).reset_index(drop=True)
    df = df.drop(columns="_row")

    # --- snapshot completeness / calendar coverage
    sizes = df.groupby("date").size()
    q.short_snapshots = [str(d.date()) for d, n in sizes.items() if n < C.CHART_SIZE]
    full = pd.date_range(df["date"].min(), df["date"].max())
    q.missing_calendar_days = [str(d.date()) for d in full.difference(sizes.index)]
    q.snapshots = int(sizes.shape[0])
    q.calendar_days = len(full)
    q.date_min, q.date_max = str(df["date"].min().date()), str(df["date"].max().date())
    q.rows_clean = len(df)
    q.distinct_titles = int(df["song"].nunique())
    q.distinct_tracks = int(df["track_id"].nunique())
    q.titles_shared_by_multiple_artists = int((df.groupby("song")["artist"].nunique() > 1).sum())
    return df, q


def build(path: Path | str = C.RAW_CSV) -> tuple[pd.DataFrame, QualityReport]:
    """Convenience: load + validate + clean."""
    return clean(load_raw(path))
