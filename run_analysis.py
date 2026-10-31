#!/usr/bin/env python
"""One command to reproduce everything:

    python run_analysis.py

1. load + validate + clean the raw CSV           -> data/processed/
2. engineer features and run every analysis      -> data/processed/*.csv, reports/results_summary.json
3. draw all figures                              -> reports/figures/
4. build the research paper and executive summary -> reports/*.pdf
"""
from __future__ import annotations

import json
import sys
import warnings
from pathlib import Path

ROOT = Path(__file__).resolve().parent
sys.path.insert(0, str(ROOT / "src"))
warnings.filterwarnings("ignore")

import numpy as np
import pandas as pd

from top50 import analysis as A
from top50 import config as C
from top50 import pipeline as P
from top50 import plots, report


def _jsonable(o):
    if isinstance(o, (np.integer,)):
        return int(o)
    if isinstance(o, (np.floating,)):
        return None if np.isnan(o) else float(o)
    if isinstance(o, (pd.Timestamp,)):
        return str(o.date())
    if isinstance(o, pd.DataFrame):
        return json.loads(o.to_json(orient="records", date_format="iso"))
    if isinstance(o, pd.Series):
        return json.loads(o.to_json(date_format="iso"))
    raise TypeError(type(o))


def main(raw: Path = C.RAW_CSV, skip_reports: bool = False) -> dict:
    C.PROCESSED_DIR.mkdir(parents=True, exist_ok=True)
    C.FIG_DIR.mkdir(parents=True, exist_ok=True)

    print("[1/4] Loading, validating and cleaning ...")
    df, q = P.build(raw)
    out = df.copy()
    out["artist_list"] = out["artist_list"].map(" | ".join)
    out.to_csv(C.PROCESSED_DIR / "clean_chart.csv", index=False)
    (C.PROCESSED_DIR / "data_quality_report.json").write_text(json.dumps(q.to_dict(), indent=2))

    print("[2/4] Feature engineering and analysis ...")
    R = A.run_all(df)
    R["tracks"].to_csv(C.PROCESSED_DIR / "track_metrics.csv", index=False)
    R["artists"].to_csv(C.PROCESSED_DIR / "artist_metrics.csv", index=False)
    R["daily"].to_csv(C.PROCESSED_DIR / "daily_metrics.csv", index=False)
    R["moves"].to_csv(C.PROCESSED_DIR / "rank_movements.csv", index=False)
    R["events"].to_csv(C.PROCESSED_DIR / "high_turnover_events.csv", index=False)
    R["robustness"]["table"].to_csv(C.PROCESSED_DIR / "robustness_check.csv", index=False)
    summary = {k: R[k] for k in ("kpis", "rank_dist", "movement", "entry_exit", "daily_summary", "archetypes")}
    summary["song"] = {k: v for k, v in R["song"].items() if k not in ("longest", "top_popularity")}
    summary["artist"] = {k: v for k, v in R["artist"].items() if k not in ("monthly_share_top5", "lead_artist_slot_days_top")}
    summary["popularity"] = {k: v for k, v in R["popularity"].items() if k not in ("ramp", "tier_table", "bands")}
    summary["popularity"]["tier_table"] = R["popularity"]["tier_table"].reset_index()
    summary["album_drops"] = {k: v for k, v in R["album_drops"].items() if k != "biggest"}
    summary["quality"] = q.to_dict()
    (C.REPORTS_DIR / "results_summary.json").write_text(json.dumps(summary, indent=2, default=_jsonable))

    print("[3/4] Drawing figures ...")
    figs = plots.make_all(df, R)

    if not skip_reports:
        print("[4/4] Building PDF reports ...")
        report.build_research_paper(df, q, R, figs, C.REPORTS_DIR / "research_paper.pdf")
        report.build_executive_summary(df, q, R, figs, C.REPORTS_DIR / "executive_summary.pdf")
    print("Done. Outputs in", C.PROCESSED_DIR, "and", C.REPORTS_DIR)
    return R


if __name__ == "__main__":
    main()
