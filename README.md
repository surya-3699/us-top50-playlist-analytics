<div align="center">

# 🎵 US Top 50 Playlist Performance & Song Popularity Trend Analysis

**End-to-end analytics of 18 months of daily chart data for Atlantic Recording Corporation**

![Python](https://img.shields.io/badge/Python-3.10%2B-3776AB?logo=python&logoColor=white)
![Streamlit](https://img.shields.io/badge/Dashboard-Streamlit-FF4B4B?logo=streamlit&logoColor=white)
![pandas](https://img.shields.io/badge/pandas-SciPy-150458?logo=pandas&logoColor=white)
![Tests](https://img.shields.io/badge/tests-28%20passing-2ea44f)
![Status](https://img.shields.io/badge/status-complete-2f5d9e)

[**Live Dashboard**](https://YOUR-APP-NAME.streamlit.app) · [**Research Paper (PDF)**](reports/research_paper.pdf) · [**Executive Summary (PDF)**](reports/executive_summary.pdf) · [**Methodology**](docs/METHODOLOGY.md)

</div>

---

## Table of Contents
1. [Overview](#1-overview)
2. [Key Findings](#2-key-findings)
3. [Deliverables](#3-deliverables)
4. [Dashboard](#4-dashboard)
5. [Data and Quality Assurance](#5-data-and-quality-assurance)
6. [Methodology and KPIs](#6-methodology-and-kpis)
7. [Getting Started](#7-getting-started)
8. [Deployment](#8-deployment)
9. [Testing](#9-testing)
10. [Project Structure](#10-project-structure)
11. [Limitations](#11-limitations)
12. [Tech Stack](#12-tech-stack)

---

## 1. Overview

Playlist position strongly influences streams and artist visibility, yet daily chart data is rarely analysed in a structured way. This project turns **27,800 daily US Top 50 chart entries** into evidence that answers four business questions:

| Question | Where answered |
|---|---|
| How stable are playlist rankings? | Paper §4.1, Dashboard → *Playlist Timeline* |
| How long do songs stay relevant? | Paper §4.2, Dashboard → *Song Trends* |
| Which artists dominate and recur? | Paper §4.3, Dashboard → *Artist Dominance* |
| How do duration, explicit content and album type relate to popularity? | Paper §4.4–4.5, Dashboard → *Popularity vs Rank*, *Content Attributes* |

> **Scope:** historical, descriptive analytics only. The project does not forecast chart performance or build recommendation models, as specified in the brief.

| Dataset facts | |
|---|---|
| Period | 18 May 2024 – 27 Nov 2025 |
| Daily snapshots | 555 (exactly 50 positions each after cleaning) |
| Distinct songs / artists | 977 / 282 |
| Source file | `data/raw/Atlantic_United_States.csv` |

## 2. Key Findings

| # | Finding | Evidence |
|---|---|---|
| 1 | **Chart life is highly skewed.** | Median song stays **7 days**; the **8.6%** lasting 90+ days occupy **56%** of all slots and **71%** of Top-10 slots. |
| 2 | **Songs are front-loaded.** | **69%** reach their best rank on their entry day; median exit position is 43. |
| 3 | **Peak rank overstates success.** | 134 songs reached the Top 10 but left within two weeks; 21 never reached it yet lasted 90+ days. |
| 4 | **Artist dominance is moderate, not closed.** | Top-10 acts hold **41%** of chart points; **57%** of acts chart only once. |
| 5 | **Popularity tracks rank loosely.** | Spearman ρ = **−0.25**; scores ramp from ~72 on debut day to ~90 by day 30. |
| 6 | **Explicit content is not a performance lever.** | 48% of slots, with negligible differences in rank and popularity (|Cliff's δ| < 0.15). |
| 7 | **Singles outlast album tracks; album drops fade fast.** | Median life 13 vs 6 days; 64% of album-drop songs are gone within a week vs 50% of other entrants. |

<p align="center">
  <img src="reports/figures/02_longevity.png" width="48%" alt="Longevity distribution and survival curve">
  <img src="reports/figures/06_artist_dominance.png" width="48%" alt="Artist dominance index">
</p>

Full statistical treatment, effect sizes and a sensitivity analysis are in the [research paper](reports/research_paper.pdf).

## 3. Deliverables

| Deliverable | Description | Location |
|---|---|---|
| 📄 Research paper | 17 pages: data validation, methods, findings, KPI scorecard, recommendations, limitations | `reports/research_paper.pdf` |
| 📊 Interactive dashboard | 7-tab Streamlit app with live filters | `dashboard/app.py` |
| 📝 Executive summary | 2-page stakeholder brief | `reports/executive_summary.pdf` |
| 🧪 Test suite | 28 automated tests | `tests/` |
| 📚 Documentation | KPI definitions, treatments, data dictionary | `docs/METHODOLOGY.md` |

## 4. Dashboard

| Tab | Capability |
|---|---|
| **Overview** | KPI cards, popularity trend (7-day rolling), daily chart turnover, filtered CSV export |
| **Playlist Timeline** | Pick any date: full Top 50 with cover art, movement arrows (▲ ▼ NEW), rank trajectories and heatmap |
| **Song Trends** | Compare up to 12 songs; longevity ranking; peak-vs-longevity; volatility; fast risers and slow decliners |
| **Artist Dominance** | Artist Dominance Index leaderboard, depth-vs-durability, share over time |
| **Popularity vs Rank** | Density map, tier distributions, post-entry popularity ramp |
| **Content Attributes** | Explicit vs non-explicit, single vs album, duration, album size, collaborations, with effect sizes |
| **Insights & Data Quality** | Key findings, validation report, treatments applied |

**Sidebar filters:** date range · rank range · album type · explicit content · artist(s) · song(s). Every metric is recomputed on the filtered view.

## 5. Data and Quality Assurance

Validation uncovered issues beyond a generic checklist. Each is handled explicitly and logged; nothing is silently altered.

| Issue | Finding | Treatment |
|---|---|---|
| Duplicate snapshot | `2025-03-01` contains two full snapshots (100 rows) | First snapshot kept |
| Missing days | 4 calendar days absent | Not interpolated; movement stats use consecutive days only |
| Stale snapshots | 58 days identical to the previous day | Flagged; excluded from rank-movement statistics |
| Zero popularity | 189 rows (68% on debut days of mass releases) | Treated as missing; filled with the song's own median (21 rows stay missing) |
| High-turnover days | 14 days replaced >50% of the chart; 13 were single-act takeovers | Retained and flagged; **robustness check** re-runs results without them, conclusions hold |
| Artist formatting | Collaborations written with ` & `; name variants | Standardised; split with protected names (e.g. *Earth, Wind & Fire*) |

Machine-readable report: `data/processed/data_quality_report.json`.

## 6. Methodology and KPIs

| KPI | Definition |
|---|---|
| **Days on Chart** | Distinct snapshot dates a song appears |
| **Average Rank** | Mean position across a song's days (lower is better) |
| **Rank Volatility Index** | Sample standard deviation of daily position (songs with ≥7 days) |
| **Popularity Trend Score** | 7-day rolling mean of chart popularity; per-song slope for ≥14 days |
| **Artist Dominance Index** | Share of all chart points (#1 = 50 pts … #50 = 1 pt); collaboration points split equally so shares sum to 100% |
| **Explicit Content Share** | Share of chart slots held by explicit songs |

**Statistics:** rank-based and distribution-free methods (Spearman, Mann-Whitney U, Kruskal-Wallis) with **Cliff's δ** effect sizes. Comparisons are made at song level (n = 977) because daily rows for the same song are not independent. Songs observed at the start or end of the window are excluded from entry/exit statistics to avoid censoring bias.

Full definitions and the data dictionary: [`docs/METHODOLOGY.md`](docs/METHODOLOGY.md).

## 7. Getting Started

**Prerequisites:** Python 3.10 or newer.

```bash
# 1. Clone
git clone https://github.com/surya-3699/us-top50-playlist-analytics.git
cd us-top50-playlist-analytics

# 2. Create and activate a virtual environment
python -m venv .venv
.venv\Scripts\activate            # Windows
# source .venv/bin/activate       # macOS / Linux

# 3. Install dependencies
pip install -r requirements-dev.txt

# 4. Launch the dashboard
streamlit run dashboard/app.py    # opens http://localhost:8501

# 5. (Optional) Rebuild cleaned data, figures and both PDFs
python run_analysis.py
```

`run_analysis.py` reproduces every output from the raw CSV: cleaned data and metric tables in `data/processed/`, figures in `reports/figures/`, and both PDF reports.

## 8. Deployment

**Streamlit Community Cloud (free):**
1. Push the repository to GitHub.
2. Open [share.streamlit.io](https://share.streamlit.io) → **Create app**.
3. Select the repository and the `main` branch; set the main file path to `dashboard/app.py`.
4. Deploy. Dependencies are read from `requirements.txt`.

**Docker:**
```bash
docker build -t top50-analytics .
docker run -p 8501:8501 top50-analytics
```

## 9. Testing

```bash
pytest -q          # 28 tests
```

| Suite | Covers |
|---|---|
| `test_pipeline.py` | Cleaning rules, duplicate snapshots, rank validation, popularity imputation, artist parsing |
| `test_features_analysis.py` | KPI formulas verified against manual calculations, effect sizes, headline results, robustness |
| `test_filters.py` | Sidebar filter logic |
| `test_dashboard_smoke.py` | Executes the full dashboard script across several filter scenarios |

A GitHub Actions workflow (`.github/workflows/ci.yml`) runs the suite on every push.

## 10. Project Structure

```
├── dashboard/
│   ├── app.py                  # Streamlit application
│   └── charts.py               # Plotly chart builders
├── src/top50/
│   ├── pipeline.py             # Load, validate, clean
│   ├── features.py             # Song, artist and daily metrics
│   ├── analysis.py             # Statistical analyses
│   ├── filters.py              # Dashboard filter logic
│   ├── plots.py                # Static figures
│   └── report.py               # PDF report builder
├── data/
│   ├── raw/                    # Original CSV
│   └── processed/              # Cleaned data and metric tables
├── reports/                    # PDFs, figures, results summary
├── docs/METHODOLOGY.md
├── tests/
├── run_analysis.py             # One-command reproduction
├── requirements.txt
└── Dockerfile
```

## 11. Limitations

- **Single playlist and one holiday season.** Seasonal conclusions rest on one December.
- **No streams, revenue, genre or release dates.** Business impact is inferred from chart behaviour, not measured.
- **Playlist position is algorithmic.** Takeover days reflect chart construction as much as listener demand; a sensitivity analysis tests this.
- **Popularity lags and is partly missing.** Post-entry ramp estimates include survivorship.
- **Effect sizes are mostly small.** With large samples, small differences are statistically significant; the paper reports effect sizes alongside p-values.

## 12. Tech Stack

**Python** · pandas · NumPy · SciPy · Matplotlib · Plotly · Streamlit · ReportLab · pytest · Docker · GitHub Actions

---

<div align="center">

Built by **Boina Naveen Venkata Durga Gopinadh** · BSc Computer Science · B.V. Raju College, Bhimavaram
Project completed as part of the **Unified Mentor** data analytics programme

[GitHub](https://github.com/surya-3699) · [Live Dashboard](https://YOUR-APP-NAME.streamlit.app)

</div>
