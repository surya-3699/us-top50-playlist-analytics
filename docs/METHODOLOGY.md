# Methodology, KPI definitions and data dictionary

## Pipeline (src/top50/pipeline.py)
1. Parse `dd-mm-YYYY` dates; validate columns; validate position in 1-50.
2. A date containing more than one snapshot (position stops increasing) keeps the **first** snapshot (2025-03-01).
3. Standardise whitespace; merge case/accent variants of an artist name; split credits on ` & ` (protected acts: Earth, Wind & Fire; Tyler, The Creator; ...).
4. Drop duplicate song-date rows (none remain after step 2).
5. `popularity == 0` is treated as missing and filled with the song's own median (21 rows / 19 songs remain missing).
6. Derived: `duration_min`, `track_id` (= song + artist credit), `lead_artist`, `is_collab`, tier / duration / album-size bins.

## KPIs
| KPI | Definition |
|---|---|
| Days on Chart | distinct snapshot dates a song appears |
| Average Rank | mean position over a song's days (lower = better) |
| Best Rank | minimum position |
| Rank Volatility Index | sample std. dev. of daily position, songs with >=7 days |
| Popularity Trend Score | 7-day rolling mean of chart popularity (daily view); per-song slope (>=14 days) |
| Artist Dominance Index | 100 x act's chart points / all chart points; #1 = 50 pts ... #50 = 1 pt; collaboration points split equally |
| Explicit Content Share | share of chart slots (rows) with `is_explicit` |

## Other derived measures
* **Churn / new entries**: songs present today but not yesterday (consecutive calendar days only).
* **Stale snapshot**: identical (positions and songs) to the previous day. 58 found; excluded from rank-movement stats.
* **High-turnover day**: Jaccard overlap with previous day < 0.5 (14 days).
* **Archetypes** (rule-based): Evergreen Hit (>=90 d, avg rank <=25) - Long-run Catalog (>=90 d) - Top-10 Hit (best <=10, >=14 d) - Flash Peak (best <=10, <14 d) - Brief Visitor (<=7 d) - Chart Regular.
* **Album-drop event**: >=5 songs sharing one album cover URL entering on the same day.
* **Censoring**: songs on the first/last snapshot are excluded from entry/exit statistics.

## Statistics
Spearman correlation; Mann-Whitney U and Cliff's delta (|d|<0.15 negligible, <0.33 small, <0.47 medium); Kruskal-Wallis for >2 groups. Comparisons are at song level (n=977), not row level.

## Data dictionary (raw)
| Column | Description |
|---|---|
| date | snapshot date (dd-mm-YYYY) |
| position | rank 1-50 |
| song / artist | title / credited artist(s) |
| popularity | popularity score 0-100 (0 treated as missing) |
| duration_ms | song length in milliseconds |
| album_type | single / album / compilation |
| total_tracks | tracks in the release |
| is_explicit | explicit flag |
| album_cover_url | artwork URL (used as an album identifier) |
