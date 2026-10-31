# 🎵 US Top 50 Playlist Performance & Song Popularity Trend Analysis
Unified Mentor data-analytics project · Atlantic Recording Corporation · historical analytics (no prediction)

**Data:** 27,800 chart entries · 18 May 2024 → 27 Nov 2025 · 555 daily snapshots · 977 songs · 282 acts

## Deliverables (as required by the brief)
| Deliverable | File |
|---|---|
| Research paper (EDA, insights, recommendations) | `reports/research_paper.pdf` (17 pp) |
| Streamlit dashboard (live analytics) | `dashboard/app.py` |
| Executive summary for stakeholders | `reports/executive_summary.pdf` (2 pp) |
| Supporting: figures, cleaned data, KPI tables, tests, methodology | `reports/figures/`, `data/processed/`, `tests/`, `docs/METHODOLOGY.md` |

## Quick start
```bash
python -m venv .venv && source .venv/bin/activate      # Windows: .venv\Scripts\activate
pip install -r requirements-dev.txt
streamlit run dashboard/app.py                          # dashboard
python run_analysis.py                                  # regenerates data/processed, figures and both PDFs
pytest -q                                               # 28 tests
```

## Dashboard modules (brief → implementation)
| Required | Where |
|---|---|
| Playlist timeline explorer | tab 🗓️ - pick any day: full Top 50 with covers, move arrows (▲▼/NEW), rank trajectories + heatmap |
| Song ranking trend charts | tab 🎶 - compare up to 12 songs: rank and rolling-popularity trends, longevity, scorecard, risers/decliners |
| Artist dominance leaderboard | tab 🎤 - Artist Dominance Index, depth-vs-durability, share over time |
| Popularity vs rank scatter plots | tab 📈 - density, sample scatter, tier boxes, popularity ramp |
| Explicit vs non-explicit panels | tab 🧪 - plus single/album, duration, album size, effect sizes |
| Date range, artist & song filters, rank slider, album type toggle | sidebar (+ explicit filter); every metric recomputes on the filtered view |

## Key results
* Median song stays **7 days**; the **8.6%** lasting 90+ days hold **56%** of all slots and **71%** of Top-10 slots.
* **69%** of songs peak on their entry day - charts are front-loaded decay curves.
* Top-10 acts = **41%** of chart points; **57%** of acts chart once. Popularity vs rank ρ = −0.25.
* Explicit share 48% with **no meaningful** rank/popularity gap; singles outlast album tracks (13 vs 6 days); album-drop songs fade faster (64% gone within a week vs 50%).

## Things in the data the brief did not mention (all handled and documented)
2025-03-01 holds two full snapshots · 4 missing days · 58 stale (repeated) snapshots · 189 zero-popularity rows (68% on debut days of single-act takeovers) · 14 high-turnover days (13 single-act takeovers; 28 Dec 2024 = holiday chart ending). Results were re-run without takeover songs and conclusions held (`reports/research_paper.pdf` §7).

## Deploy (free)
**Streamlit Community Cloud:** push this folder to GitHub → share.streamlit.io → New app → main file `dashboard/app.py`. Requirements come from `requirements.txt`; the 3.8 MB raw CSV is in the repo.
**Docker:** `docker build -t top50 . && docker run -p 8501:8501 top50`.

## Notes
* The brief's header mentions "Toronto Government Parks, Forestry & Recreation" and "government stakeholders" - this looks like a template carry-over; the data and context are Atlantic Records, so the summary is written for general non-technical stakeholders.
* The brief says "popularity from Atlantic API"; field semantics match a Spotify-style 0-100 popularity score.
* The dashboard was smoke-tested against stand-ins for Streamlit/Plotly (`tests/test_dashboard_smoke.py`); a real-browser check on your machine is still recommended before submission.

## Layout
```
src/top50/   pipeline.py (validate/clean) · features.py · analysis.py · plots.py · report.py · filters.py
dashboard/   app.py · charts.py          tests/  28 tests          docs/  METHODOLOGY.md
data/raw/    original CSV                data/processed/  cleaned + metric tables
reports/     research_paper.pdf · executive_summary.pdf · figures/ · results_summary.json
```
