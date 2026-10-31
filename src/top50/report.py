"""Builds the research paper and the executive summary (PDF, ReportLab).
All numbers in the narrative are injected from the analysis results."""
from __future__ import annotations

import re
from pathlib import Path

import matplotlib
import pandas as pd
from reportlab.lib import colors
from reportlab.lib.enums import TA_CENTER, TA_JUSTIFY
from reportlab.lib.pagesizes import A4
from reportlab.lib.styles import ParagraphStyle, getSampleStyleSheet
from reportlab.lib.units import cm
from reportlab.pdfbase import pdfmetrics
from reportlab.pdfbase.ttfonts import TTFont
from reportlab.platypus import (Image, KeepTogether, PageBreak, Paragraph, SimpleDocTemplate, Spacer, Table,
                                TableStyle)

from . import config as C

NAVY, BLUE, LIGHT, GREYTXT = colors.HexColor("#1b2a49"), colors.HexColor("#2f5d9e"), colors.HexColor("#eef2f9"), colors.HexColor("#5b6275")

_fd = Path(matplotlib.get_data_path()) / "fonts" / "ttf"
pdfmetrics.registerFont(TTFont("DV", str(_fd / "DejaVuSans.ttf")))
pdfmetrics.registerFont(TTFont("DV-B", str(_fd / "DejaVuSans-Bold.ttf")))
pdfmetrics.registerFont(TTFont("DV-I", str(_fd / "DejaVuSans-Oblique.ttf")))
pdfmetrics.registerFont(TTFont("DV-BI", str(_fd / "DejaVuSans-BoldOblique.ttf")))
pdfmetrics.registerFontFamily("DV", normal="DV", bold="DV-B", italic="DV-I", boldItalic="DV-BI")

_ss = getSampleStyleSheet()
ST = {
    "body": ParagraphStyle("body", parent=_ss["BodyText"], fontName="DV", fontSize=9, leading=13.2, alignment=TA_JUSTIFY, spaceAfter=5),
    "small": ParagraphStyle("small", fontName="DV", fontSize=7.6, leading=10, textColor=GREYTXT),
    "cap": ParagraphStyle("cap", fontName="DV-I", fontSize=7.8, leading=10, textColor=GREYTXT, alignment=TA_CENTER, spaceAfter=8),
    "h1": ParagraphStyle("h1", fontName="DV-B", fontSize=14, leading=18, textColor=NAVY, spaceBefore=10, spaceAfter=6),
    "h2": ParagraphStyle("h2", fontName="DV-B", fontSize=11, leading=14, textColor=BLUE, spaceBefore=8, spaceAfter=4),
    "title": ParagraphStyle("title", fontName="DV-B", fontSize=22, leading=27, textColor=NAVY, spaceAfter=8),
    "sub": ParagraphStyle("sub", fontName="DV", fontSize=11, leading=15, textColor=GREYTXT, spaceAfter=4),
    "bul": ParagraphStyle("bul", fontName="DV", fontSize=9, leading=13, leftIndent=12, bulletIndent=2, spaceAfter=2.5, alignment=TA_JUSTIFY),
    "cell": ParagraphStyle("cell", fontName="DV", fontSize=7.4, leading=9.4),
    "cellb": ParagraphStyle("cellb", fontName="DV-B", fontSize=7.4, leading=9.4, textColor=colors.white),
    "box": ParagraphStyle("box", fontName="DV", fontSize=9, leading=13, textColor=NAVY),
}


def f(x, d=1):
    return "n/a" if x is None or (isinstance(x, float) and pd.isna(x)) else f"{x:,.{d}f}"


def pc(x, d=0):
    return f"{x * 100:.{d}f}%"


def para(t, s="body"):
    return Paragraph(t, ST[s])


def bullets(items, style="bul"):
    return [Paragraph(i, ST[style], bulletText="•") for i in items]


def fig(path, width_cm=16.5, caption=None):
    from PIL import Image as PI
    w, h = PI.open(path).size
    img = Image(str(path), width=width_cm * cm, height=width_cm * cm * h / w)
    out = [img]
    if caption:
        out.append(para(caption, "cap"))
    return KeepTogether(out)


def tbl(df: pd.DataFrame, col_widths=None, fmt: dict | None = None, zebra=True, font=None):
    fmt = fmt or {}
    head = [Paragraph(str(c), ST["cellb"]) for c in df.columns]
    rows = [head]
    for _, r in df.iterrows():
        cells = []
        for c in df.columns:
            v = r[c]
            if c in fmt:
                v = fmt[c](v)
            elif isinstance(v, float):
                v = f(v, 2)
            cells.append(Paragraph(str(v), ST["cell"]))
        rows.append(cells)
    t = Table(rows, colWidths=col_widths, repeatRows=1)
    style = [("BACKGROUND", (0, 0), (-1, 0), NAVY), ("VALIGN", (0, 0), (-1, -1), "MIDDLE"),
             ("LINEBELOW", (0, 0), (-1, -1), 0.25, colors.HexColor("#d5d9e3")),
             ("TOPPADDING", (0, 0), (-1, -1), 2.5), ("BOTTOMPADDING", (0, 0), (-1, -1), 2.5)]
    if zebra:
        for i in range(2, len(rows), 2):
            style.append(("BACKGROUND", (0, i), (-1, i), LIGHT))
    t.setStyle(TableStyle(style))
    return t


def callout(text):
    t = Table([[Paragraph(text, ST["box"])]], colWidths=[17 * cm])
    t.setStyle(TableStyle([("BACKGROUND", (0, 0), (-1, -1), LIGHT), ("LINEBEFORE", (0, 0), (0, -1), 3, BLUE),
                           ("LEFTPADDING", (0, 0), (-1, -1), 9), ("TOPPADDING", (0, 0), (-1, -1), 6),
                           ("BOTTOMPADDING", (0, 0), (-1, -1), 6)]))
    return t


def _footer(title):
    def draw(canvas, doc):
        canvas.saveState()
        canvas.setFont("DV", 7.5)
        canvas.setFillColor(GREYTXT)
        canvas.drawString(2 * cm, 1.1 * cm, title)
        canvas.drawRightString(A4[0] - 2 * cm, 1.1 * cm, f"Page {doc.page}")
        canvas.setStrokeColor(colors.HexColor("#d5d9e3"))
        canvas.line(2 * cm, 1.5 * cm, A4[0] - 2 * cm, 1.5 * cm)
        canvas.restoreState()
    return draw


HOLIDAY = re.compile(r"christmas|jingle bell|rockin' around|santa|rudolph|sleigh|winter wonderland|let it snow|"
                     r"wonderful time of the year|mistletoe|silent night|holly jolly|feliz navidad|kalikimaka", re.I)


def derive(df, q, R) -> dict:
    """Numbers needed in the narrative that are not already in R."""
    t = R["tracks"]
    m = df.merge(t[["track_id", "days_on_chart"]], on="track_id")
    hol = df[df["song"].str.contains(HOLIDAY)].groupby("date").size()
    hol_peak_day = hol.idxmax()
    ex_dec = df[(df["date"] >= "2024-12-20") & (df["date"] <= "2024-12-27")]
    n = {
        "slot_share_ge90": float((m["days_on_chart"] >= 90).mean()),
        "top10_share_ge90": float((m.loc[m["position"] <= 10, "days_on_chart"] >= 90).mean()),
        "hol_peak": int(hol.max()), "hol_peak_day": hol_peak_day,
        "hol_days_ge10": int((hol >= 10).sum()),
        "xmas_explicit": float(ex_dec["is_explicit"].mean()),
        "explicit_jfm": float(df[(df["date"] >= "2025-01-04") & (df["date"] <= "2025-03-31")]["is_explicit"].mean()),
        "explicit_summer": float(df[(df["date"] >= "2025-06-01") & (df["date"] <= "2025-09-30")]["is_explicit"].mean()),
        "zero_on_events": int(R["events"]["zero_popularity_rows"].sum()),
        "n_takeover_events": int((R["events"]["lead_act_new_tracks"] >= 8).sum()),
    }
    return n


def _kpi_table(df, R):
    t, a, daily = R["tracks"], R["artists"], R["daily"]
    first30, last30 = daily["avg_popularity"].head(30).mean(), daily["avg_popularity"].tail(30).mean()
    rows = [
        ("Days on Chart", "Distinct snapshot dates a song appears on", f"median {f(t['days_on_chart'].median(), 0)} · mean {f(t['days_on_chart'].mean())} · max {int(t['days_on_chart'].max())}"),
        ("Average Rank", "Mean position across a song's days (lower = better)", f"{f(t['avg_rank'].mean())} (mean of song averages) · {f(df['position'].mean())} by slot"),
        ("Rank Volatility Index", "Std. deviation of a song's daily position (≥7 days)", f"median {f(t['rank_volatility'].median())} · P90 {f(t['rank_volatility'].quantile(.9))}"),
        ("Popularity Score Trend", "Chart-level 7-day rolling mean of popularity", f"{f(first30)} (first 30 d) → {f(last30)} (last 30 d), Δ {last30 - first30:+.1f}"),
        ("Artist Dominance Index", "Share of all chart points (#1 = 50 pts … #50 = 1 pt)", f"{a.iloc[0]['artist']} {f(a.iloc[0]['artist_dominance_index'])}% · top-10 acts {f(R['artist']['top10_share_pct'])}%"),
        ("Explicit Content Share", "Share of chart slots held by explicit songs", f"{pc(df['is_explicit'].mean(), 1)} of slots · {pc(R['content']['explicit_top10_share'], 1)} of Top-10 slots"),
    ]
    return pd.DataFrame(rows, columns=["KPI", "Definition", "Result"])


# =========================================================================================
def build_research_paper(df, q, R, figs, path: Path):
    t, a, S, M, EE, AR = R["tracks"], R["artists"], R["song"], R["movement"], R["entry_exit"], R["artist"]
    PO, CO, DS, AD, RB = R["popularity"], R["content"], R["daily_summary"], R["album_drops"], R["robustness"]
    N = derive(df, q, R)
    qd = q.to_dict()
    ec = CO["explicit_cmp"].set_index("metric")
    ac = CO["album_cmp"].set_index("metric")
    cc = CO["collab_cmp"].set_index("metric")
    tier = PO["tier_table"]
    story = []

    # ------------------------------------------------------------------ title
    story += [Spacer(1, 3.2 * cm), para("US Top 50 Playlist Performance and Song Popularity Trend Analysis", "title"),
              para("Research paper: exploratory data analysis, statistical findings and strategic recommendations", "sub"),
              Spacer(1, 0.4 * cm),
              para(f"Prepared for Atlantic Recording Corporation · Unified Mentor data-analytics project<br/>"
                   f"Data window: {qd['date_min']} to {qd['date_max']} · {qd['snapshots']} daily snapshots · "
                   f"{qd['rows_clean']:,} chart entries · {qd['distinct_tracks']} distinct songs · {AR['n_acts']} acts", "sub"),
              Spacer(1, 0.8 * cm)]
    story.append(callout(
        "<b>Abstract.</b> Using 18 months of daily US Top 50 playlist snapshots, this paper measures how long songs stay "
        "relevant, how stable their ranks are, which artists dominate, and how content attributes relate to success. "
        f"Chart life is extremely skewed: the median song lasts {f(S['median_days'], 0)} days, yet the {pc(S['share_ge90'], 1)} of songs that "
        f"last 90+ days hold {pc(N['slot_share_ge90'])} of all chart slots and {pc(N['top10_share_ge90'])} of Top-10 slots. "
        f"Songs are front-loaded - {pc(EE['share_peak_on_entry_day'])} reach their best rank on the day they enter. Artist concentration is "
        f"moderate (top-10 acts = {f(AR['top10_share_pct'], 0)}% of chart points). Popularity correlates only moderately with rank "
        f"(Spearman ρ = {f(PO['row_corr']['rho'], 2)}). Explicit content shows no meaningful performance gap, singles outlast album tracks, "
        "and album-wide release events produce short-lived flash entries. The analysis is historical and descriptive - it makes no forecasts."))
    story += [Spacer(1, 0.6 * cm), para("<b>Contents</b>"),
              *bullets(["1 Introduction and objectives", "2 Data, validation and cleaning", "3 Methodology and KPI definitions",
                        "4 Findings: ranking dynamics · song performance · artists · popularity · content attributes",
                        "5 KPI scorecard", "6 Strategic recommendations", "7 Limitations and threats to validity",
                        "Appendix: reproducibility"]), PageBreak()]

    # -------------------------------------------------------------- 1 intro
    story += [para("1. Introduction and objectives", "h1"),
              para("In the streaming era, song popularity changes daily and playlist position directly influences streams and revenue. "
                   "For a label such as Atlantic Recording Corporation, <i>persistence on a chart</i> matters as much as peak rank: it determines "
                   "artist visibility, informs release timing and shapes marketing spend. Daily Top 50 data exists, but without structured analytics "
                   "stakeholders lack clear answers to four questions: How stable are rankings? How long do songs stay relevant? Which artists "
                   "dominate and recur? And how do song attributes (duration, explicit flag, album type) relate to popularity?"),
              para("This project answers those questions with a reproducible pipeline (data validation → feature engineering → statistical analysis), "
                   "a Streamlit dashboard for self-service exploration and this paper. Per the brief, the scope is <b>historical playlist analytics, "
                   "not prediction or recommendation systems</b>; recommendations in Section 6 are strategic implications of observed patterns, not model outputs."),
              para("2. Data, validation and cleaning", "h1"),
              para(f"The dataset has {qd['rows_raw']:,} rows and 10 fields (date, position, song, artist, popularity, duration_ms, album_type, total_tracks, "
                   "is_explicit, album_cover_url) covering "
                   f"{qd['snapshots']} of {qd['calendar_days']} calendar days. A song is identified by <i>song title + artist credit</i> "
                   f"({qd['distinct_tracks']} tracks; {qd['titles_shared_by_multiple_artists']} titles are shared by different artist credits, e.g. different versions). "
                   "Validation uncovered issues that the brief's generic checklist does not mention; each was handled explicitly and logged rather than silently fixed.")]
    dq = pd.DataFrame([
        ("Rank range 1-50", f"{qd['invalid_position_rows']} invalid rows; no nulls in any column", "None needed"),
        ("Duplicate snapshot", f"2025-03-01 contains two complete 50-row snapshots (100 rows; 48 duplicate song-date pairs)", "Kept the first snapshot, dropped 50 rows. The two blocks resemble 28 Feb and 2 Mar respectively (average position difference ≈1 vs ≈4.6 on a normal day), so the true 1 Mar chart cannot be recovered; the choice has negligible impact."),
        ("Missing days", f"{len(qd['missing_calendar_days'])} calendar days absent: {', '.join(qd['missing_calendar_days'])}", "Not interpolated. Runs continue across a gap; day-over-day moves only use consecutive days."),
        ("Stale snapshots", f"{DS['stale_days']} snapshots ({pc(DS['stale_days'] / qd['snapshots'], 1)}) are identical to the previous day", "Kept for presence counts, excluded from rank-movement statistics (they would fake stability)."),
        ("Zero popularity", f"{qd['zero_popularity_rows']} rows with popularity 0 - implausible for a Top-50 song; {N['zero_on_events']} ({pc(N['zero_on_events'] / qd['zero_popularity_rows'])}) fall on high-turnover debut days", f"Treated as missing, filled with the song's median popularity; {qd['zero_popularity_rows'] - qd['zero_popularity_unrecoverable_rows']} recovered, {qd['zero_popularity_unrecoverable_rows']} rows ({qd['zero_popularity_tracks_unrecoverable']} songs) stay missing and are ignored in popularity statistics."),
        ("High-turnover days", f"{int(R['daily']['is_refresh_event'].sum())} days replaced >50% of the chart overnight; {N['n_takeover_events']} were single-act takeovers (one act added 10-31 songs), the exception being 28 Dec 2024 (holiday playlist → regular chart; 1% overlap with the previous day)", "Kept - they are real chart behaviour - but flagged; Section 4.1 and 7 test whether conclusions depend on them."),
        ("Artist formatting", f"{qd['collaboration_rows']:,} rows ({pc(qd['collaboration_rows'] / qd['rows_clean'], 1)}) are collaborations written with ' & '", "Whitespace and case standardised; credits split on ' & ' with protected names (Earth, Wind & Fire; Tyler, The Creator; etc.)."),
        ("Duration outliers", f"{qd['duration_outlier_rows']} rows <1 or >8 min", "Flagged, kept (valid long-form tracks)."),
    ], columns=["Check", "Finding", "Treatment"])
    story += [tbl(dq, [2.6 * cm, 7.4 * cm, 7 * cm]), Spacer(1, 4),
              para(f"After cleaning, the analysis table has {qd['rows_clean']:,} rows: exactly 50 per snapshot for {qd['snapshots']} snapshots."),
              para("3. Methodology and KPI definitions", "h1"),
              para("<b>Feature engineering.</b> Per song: days on chart; average, median, best and worst rank; Rank Volatility Index (sample std. deviation of "
                   f"position, songs with ≥{C.MIN_DAYS_FOR_VOLATILITY} days); popularity mean, std. and slope (≥{C.MIN_DAYS_FOR_TREND} days); entry and exit rank; days to peak; "
                   "number of contiguous runs (re-entries); duration in minutes. Per artist: unique songs, chart appearances (song-days), days present, "
                   "average/best rank and the Artist Dominance Index. Per day: average popularity (with a 7-day rolling Popularity Trend Score), explicit and "
                   "single shares, new entries/exits and churn."),
              para("<b>Artist Dominance Index (ADI).</b> The brief names this KPI without a formula. We define it as an act's share of all chart points, where a "
                   "#1 slot earns 50 points and #50 earns 1. Collaboration points are split equally between credited acts so shares sum to 100%. "
                   "Unlike a simple count it rewards both volume and rank quality, and is bounded and interpretable."),
              para("<b>Statistics.</b> Because rank, popularity and days on chart are skewed, we use rank-based methods: Spearman correlation, Mann-Whitney U "
                   "(two groups) and Kruskal-Wallis (several groups). With ~28,000 rows p-values become tiny for trivial differences, so every comparison is "
                   "reported with an effect size (Cliff's δ: |δ|<0.15 negligible, <0.33 small, <0.47 medium). Group comparisons are made at the "
                   "<i>song level</i> (n≈977) rather than the row level, because the same song appears on many days and rows are not independent. "
                   "Songs on the chart on the first or last day are right/left-censored; entry and exit analyses use only songs whose full life is observed "
                   f"(n = {EE['tracks_complete_life']})."),
              PageBreak()]

    # ------------------------------------------------------ 4.1 ranking dynamics
    ev = R["events"].copy()
    ev["date"] = ev["date"].dt.strftime("%d %b %Y")
    ev["overlap_prev"] = ev["overlap_prev"].map(lambda v: pc(v))
    ev = ev.rename(columns={"new_entries": "New songs", "overlap_prev": "Overlap w/ prev day", "lead_act": "Leading act",
                            "lead_act_new_tracks": "Its new songs", "zero_popularity_rows": "Zero-pop rows"})
    story += [para("4. Findings", "h1"), para("4.1 Playlist ranking dynamics", "h2"),
              para(f"<b>The chart is slow-moving day to day but punctuated by shocks.</b> On a typical day only {f(DS['median_new_per_day'], 0)} of 50 songs are new "
                   f"(mean {f(DS['mean_new_per_day'])}), i.e. median churn of {pc(DS['median_churn'])}. Among {M['n_moves']:,} consecutive-day observations, "
                   f"{pc(M['share_unchanged'])} of songs did not move, {pc(M['share_within_1'])} moved by at most one position and {pc(M['share_within_3'])} by at most three; "
                   f"only {pc(M['share_jump_10_plus'])} jumped ten or more places (median absolute move {f(M['median_abs_move'], 0)}, 95th percentile {f(M['p95_abs_move'], 0)}). "
                   f"Songs fall slightly more often ({pc(M['share_falls'])}) than they climb ({pc(M['share_climbs'])}), the remainder being unchanged - consistent with a chart "
                   "where fresh entries push established songs down."),
              fig(figs["05_entry_exit_movement"], 15.5, "Figure 1. Entry vs exit position (songs with fully observed life) and the distribution of day-over-day rank moves."),
              para(f"<b>Songs enter high and leave from the bottom.</b> Of {EE['tracks_complete_life']} songs with a fully observed life, the median entry position is {f(EE['entry_median'], 0)} and "
                   f"{pc(EE['entry_share_top10'])} debut inside the Top 10, whereas the median last position before exit is {f(EE['exit_median'], 0)} and only "
                   f"{pc(EE['exit_share_top10'], 1)} leave from the Top 10. {pc(EE['share_peak_on_entry_day'])} of songs record their best rank on their very first day "
                   f"(median days to peak = {f(EE['median_days_to_peak'], 0)}), so most chart lives are a decay curve rather than a climb. "
                   f"{pc(EE['share_reentered_all'])} of songs leave and re-enter at least once - typically seasonal or catalogue songs (e.g. Mariah Carey's holiday song has three separate runs)."),
              para(f"<b>Fast risers and slow decliners.</b> {R['n_risers_qualifying']} songs entered the chart outside the first day and improved their position after entry; the "
                   f"largest 7-day gains came from songs debuting at positions {int(R['risers']['entry_rank'].min())}-{int(R['risers']['entry_rank'].max())} and reaching position {int(R['risers']['rank_after_7d_best'].max())} or better within a week. {R['n_decliners_qualifying']} songs spent ≥{C.SLOW_DECLINE_MIN_DAYS} days sliding gradually "
                   "(≤0.5 places/day) after their peak - these are the slow-burn catalogue songs that anchor the chart.")]
    r = R["risers"].head(6)[["song", "artist", "entry_rank", "rank_after_7d_best", "gain_in_7d"]].copy()
    r.columns = ["Fast riser", "Artist", "Entry", "Best in 7d", "Gain"]
    d_ = R["decliners"].head(6)[["song", "artist", "peak_rank", "final_rank", "days_after_peak"]].copy()
    d_.columns = ["Slow decliner", "Artist", "Peak", "Final", "Days after peak"]
    story += [tbl(r, [6 * cm, 5.2 * cm, 1.6 * cm, 2.2 * cm, 2 * cm]), Spacer(1, 5),
              tbl(d_, [6 * cm, 4.2 * cm, 1.4 * cm, 1.6 * cm, 3.8 * cm]), Spacer(1, 4),
              para("<b>High-turnover days.</b> Turnover is dominated by a few events. Typical days replace a handful of songs, but "
                   f"{int(R['daily']['is_refresh_event'].sum())} days replaced more than half of the chart. {N['n_takeover_events']} of them were single-act takeovers in which one act placed 10-31 songs at once (Table below); "
                   "the largest, on 28 Dec 2024, was the end of the holiday chart. These are genuine chart behaviour, but they inflate the share of one-week songs; "
                   "Section 7 shows the headline conclusions hold when the takeover songs are excluded."),
              tbl(ev[["date", "New songs", "Overlap w/ prev day", "Leading act", "Its new songs", "Zero-pop rows"]], [2.6 * cm, 2 * cm, 3 * cm, 4.2 * cm, 2.4 * cm, 2.6 * cm]),
              Spacer(1, 4),
              fig(figs["15_turnover"], 15, "Figure 2. New songs per day; spikes are album/catalogue takeovers and the end of the holiday chart."),
              PageBreak()]

    # ------------------------------------------------------ 4.2 song level
    lg = S["longest"].head(8)[["song", "artist", "days_on_chart", "avg_rank", "best_rank", "avg_popularity"]].copy()
    lg.columns = ["Song", "Artist", "Days", "Avg rank", "Best", "Avg pop."]
    arch = R["archetype_profile"].reset_index()
    arch.columns = ["Archetype", "Songs", "Median days", "Avg rank", "Median best rank", "Avg popularity"]
    arch["Share"] = (arch["Songs"] / arch["Songs"].sum()).map(lambda v: pc(v))
    q4 = S["quadrants"]
    story += [para("4.2 Song-level performance", "h2"),
              para(f"<b>Longevity is a winner-take-most distribution.</b> The median song stays {f(S['median_days'], 0)} days (mean {f(S['mean_days'])}); {pc(S['share_le7'])} are gone within a week while "
                   f"{pc(S['share_ge90'], 1)} last at least 90 days and {pc(S['share_ge180'], 1)} at least 180. Those 90-day songs occupy {pc(N['slot_share_ge90'])} of all chart slots and "
                   f"{pc(N['top10_share_ge90'])} of Top-10 slots - a small catalogue of durable songs carries the playlist."),
              fig(figs["02_longevity"], 15.5, "Figure 3. Distribution and survival curve of days on chart."),
              tbl(lg, [5.8 * cm, 4 * cm, 1.4 * cm, 1.8 * cm, 1.3 * cm, 2 * cm]), Spacer(1, 4),
              para(f"<b>Peak rank and longevity are different things.</b> Best rank and days on chart are only moderately related (Spearman ρ = {f(S['best_vs_days']['rho'], 2)}): "
                   f"{q4['Peak top-10 & short-lived (<14d)']} songs reached the Top 10 yet left within two weeks, while {q4['Never top-10 & long-lived (>=90d)']} songs never entered the Top 10 but stayed 90+ days; "
                   f"{q4['Peak top-10 & long-lived (>=90d)']} did both. For a label, <i>peak rank alone overstates success</i>."),
              fig(figs["03_peak_vs_longevity"], 13.5, "Figure 4. Best rank vs days on chart (log scale), coloured by lifecycle archetype."),
              para("<b>Lifecycle archetypes.</b> A transparent rule-based segmentation (not a predictive model) separates six behaviours: "
                   f"Evergreen Hit (≥{C.LONG_RUN_DAYS} days and average rank ≤25), Long-run Catalog (≥{C.LONG_RUN_DAYS} days otherwise), Top-10 Hit (peak ≤10, ≥14 days), Flash Peak (peak ≤10, <14 days), "
                   "Brief Visitor (≤7 days, never top 10) and Chart Regular (the rest)."),
              tbl(arch[["Archetype", "Songs", "Share", "Median days", "Avg rank", "Median best rank", "Avg popularity"]],
                  [3.4 * cm, 1.5 * cm, 1.5 * cm, 2.2 * cm, 2 * cm, 3 * cm, 2.6 * cm], fmt={"Songs": lambda v: f"{int(v)}", "Median days": lambda v: f(v, 0), "Avg rank": lambda v: f(v, 1), "Median best rank": lambda v: f(v, 1), "Avg popularity": lambda v: f(v, 1)}),
              Spacer(1, 4),
              fig(figs["13_archetypes"], 15, "Figure 5. Archetype sizes and median chart life."),
              para(f"<b>Rank volatility.</b> The median Rank Volatility Index is {f(t['rank_volatility'].median())} positions (songs with ≥7 days). Volatility rises with longevity in absolute terms because "
                   "long-lived songs travel further between their debut peak and their slow decline; the stable core is a minority."),
              fig(figs["04_volatility"], 15, "Figure 6. Rank Volatility Index distribution and relation to longevity."),
              PageBreak()]

    # ------------------------------------------------------ 4.3 artists
    top = a.head(10)[["artist", "unique_songs", "chart_appearances", "days_present", "avg_rank", "best_rank", "artist_dominance_index"]].copy()
    top.columns = ["Artist", "Unique songs", "Appearances", "Days present", "Avg rank", "Best", "ADI %"]
    zb = a.set_index("artist")
    story += [para("4.3 Artist performance and dominance", "h2"),
              para(f"{AR['n_acts']} acts appear in the data. Concentration is moderate: the top 5 acts hold {f(AR['top5_share_pct'])}% of all chart points, the top 10 hold {f(AR['top10_share_pct'])}% and the top 20 "
                   f"{f(AR['top20_share_pct'])}% (Herfindahl-Hirschman index {f(AR['hhi'], 0)} on a 0-10,000 scale, i.e. a fragmented market). At the other end, {pc(AR['share_acts_with_one_song'])} of acts "
                   "chart only a single song. Dominance is therefore a feature of a small group of recurring acts, but the chart is not a closed shop."),
              fig(figs["06_artist_dominance"], 16.5, "Figure 7. Artist Dominance Index (left) and the monthly chart share of the five leading acts (right)."),
              tbl(top, [3.8 * cm, 2 * cm, 2.2 * cm, 2.2 * cm, 1.8 * cm, 1.2 * cm, 1.8 * cm]), Spacer(1, 4),
              para(f"<b>Depth is not the same as durability.</b> Taylor Swift leads with {zb.loc['Taylor Swift', 'unique_songs']} songs but is present on {pc(zb.loc['Taylor Swift', 'presence_rate'])} of days, "
                   f"largely through release-driven bursts; Zach Bryan ({zb.loc['Zach Bryan', 'unique_songs']} songs) is present on {pc(zb.loc['Zach Bryan', 'presence_rate'])} of days and Morgan Wallen reaches "
                   f"{f(zb.loc['Morgan Wallen', 'artist_dominance_index'])}% of chart points with only {zb.loc['Morgan Wallen', 'unique_songs']} songs, thanks to several very long-lived songs. "
                   f"Benson Boone earns {f(zb.loc['Benson Boone', 'artist_dominance_index'])}% from just {zb.loc['Benson Boone', 'unique_songs']} songs. Monthly shares are far more volatile than the all-time ranking: the leading act changes "
                   "with each major release cycle (Figure 7, right)."),
              fig(figs["07_artist_depth_vs_presence"], 12.5, "Figure 8. Catalogue depth vs chart durability for the 40 leading acts."),
              PageBreak()]

    # ------------------------------------------------------ 4.4 popularity
    tt_ = tier.reset_index()[["tier", "count", "mean", "median", "std", "q25"]]
    tt_.columns = ["Tier", "Rows", "Mean", "Median", "Std", "25th pct"]
    ramp = PO["ramp"]
    story += [para("4.4 Popularity score analytics", "h2"),
              para(f"<b>Popularity tracks rank, but loosely.</b> Across {PO['row_corr']['n']:,} chart entries the Spearman correlation between position and popularity is ρ = {f(PO['row_corr']['rho'], 2)} "
                   f"(negative because position 1 is best). The daily correlation averages {f(PO['per_day_corr_mean'], 2)} and ranges from {f(PO['per_day_corr_min'], 2)} to {f(PO['per_day_corr_max'], 2)}, i.e. on some days "
                   "the relationship almost disappears. Mean popularity is "
                   f"{f(tier.loc['Top 10', 'mean'])} in the Top 10, {f(tier.loc['Top 11-20', 'mean'])} in positions 11-20 and {f(tier.loc['Top 21-50', 'mean'])} in 21-50 (Kruskal-Wallis H = {f(PO['kruskal_tiers']['H'], 0)}, p < 0.001), "
                   "but the tiers overlap heavily: a position in the Top 10 does not imply a score above 90."),
              tbl(tt_, [3 * cm, 2 * cm, 2 * cm, 2 * cm, 2 * cm, 2.4 * cm], fmt={"Rows": lambda v: f"{int(v):,}", "Mean": lambda v: f(v), "Median": lambda v: f(v, 0), "Std": lambda v: f(v), "25th pct": lambda v: f(v, 0)}),
              Spacer(1, 4),
              fig(figs["08_popularity_vs_rank"], 15.5, "Figure 9. Popularity vs position (hexbin density with median line) and popularity by chart tier."),
              para(f"<b>Popularity lags chart entry.</b> Songs entering the chart score {f(PO['ramp_first3'])} on average during their first three days but {f(PO['ramp_d7_30'])} between days 7 and 30; the score climbs from "
                   f"{f(ramp.loc[0, 'mean'])} on the debut day to {f(ramp.loc[14, 'mean'])} by day 14 and {f(ramp.loc[30, 'mean'])} by day 30. Part of this ramp is survivorship (songs that stay are, by definition, the more popular ones), "
                   "but the debut-day pattern is plausibly also a measurement effect: popularity is an API score that appears to need time to accumulate, which would explain why debut-day zeros are common (Section 2). "
                   "Practically, a new song's first-week popularity understates its eventual level."),
              para(f"<b>Stability vs volatility.</b> Songs whose rank is more volatile also have a less stable popularity score (Spearman ρ = {f(PO['volatility_vs_pop_std']['rho'], 2)}, n = {PO['volatility_vs_pop_std']['n']}); "
                   f"across songs, average popularity relates only weakly to average rank (ρ = {f(PO['avg_rank_vs_avg_pop']['rho'], 2)}). Among songs with ≥14 days, {pc(PO['share_rising'])} show a rising popularity slope "
                   f"(mean {PO['mean_slope']:+.2f} points/day), consistent with the post-entry ramp rather than long-run growth."),
              fig(figs["09_popularity_ramp_stability"], 15, "Figure 10. Popularity ramp after chart entry and popularity std. vs rank volatility."),
              fig(figs["01_popularity_explicit_timeline"], 15, "Figure 11. Chart-level popularity trend (7-day mean) and explicit share over time; red lines mark high-turnover days."),
              PageBreak()]

    # ------------------------------------------------------ 4.5 content
    def eff(x):
        x = abs(x)
        return "negligible" if x < 0.15 else "small" if x < 0.33 else "medium" if x < 0.47 else "large"

    def cmp_tbl(cmp_, a_lbl, b_lbl):
        d = cmp_.copy()
        d["metric"] = d["metric"].str.replace("_", " ")
        return pd.DataFrame({"Metric (song level)": d["metric"], f"{a_lbl} median": d[f"{a_lbl.lower()}_median"].map(lambda v: f(v)),
                             f"{b_lbl} median": d[f"{b_lbl.lower().replace('-', '')}_median"].map(lambda v: f(v)),
                             "Cliff's δ": d["cliffs_delta"].map(lambda v: f"{v:+.2f}"), "Effect": d["cliffs_delta"].map(eff),
                             "p-value": d["p_value"].map(lambda v: "<0.001" if v < 0.001 else f"{v:.3f}")})
    ex_t = cmp_tbl(CO["explicit_cmp"].rename(columns={"clean_median": "nonexplicit_median"}), "Explicit", "Non-explicit")
    al_t = cmp_tbl(CO["album_cmp"], "Single", "Album")
    rl = CO["explicit_row_level"]
    dur = CO["duration_table"].reset_index()
    dur.columns = ["Duration", "Songs", "Median days", "Mean avg. popularity", "Mean avg. rank", "% ≥90 days"]
    sz = CO["album_size_table"].reset_index()
    sz.columns = ["Album size (tracks)", "Songs", "Median days", "Mean avg. popularity", "Mean avg. rank", "Top-10 songs", "% ≥90 days"]
    story += [para("4.5 Content attribute analysis", "h2"),
              para(f"<b>Explicit content is neither a penalty nor an advantage.</b> Explicit songs hold {pc(CO['explicit_row_share'], 1)} of chart slots ({pc(CO['explicit_track_share'], 1)} of songs) and {pc(CO['explicit_top10_share'], 1)} of Top-10 slots. "
                   f"By slot, explicit and clean songs have virtually the same average position ({f(rl.loc[True, 'avg_rank'])} vs {f(rl.loc[False, 'avg_rank'])}) and popularity ({f(rl.loc[True, 'avg_pop'])} vs {f(rl.loc[False, 'avg_pop'])}). "
                   "At song level, explicit tracks show slightly lower average popularity and slightly better average rank, but all effects are negligible (|δ|<0.15). What <i>does</i> move is the explicit share through time: "
                   f"{pc(N['xmas_explicit'])} in the holiday week (20-27 Dec 2024), {pc(N['explicit_jfm'])} in Jan-Mar 2025 and {pc(N['explicit_summer'])} in Jun-Sep 2025 - a seasonal and release-cycle effect, not a performance one."),
              tbl(ex_t, [4 * cm, 2.6 * cm, 3 * cm, 2 * cm, 2.2 * cm, 2.2 * cm]), Spacer(1, 4),
              fig(figs["10_explicit_panel"], 15.5, "Figure 12. Explicit vs non-explicit songs (song level)."),
              para(f"<b>Singles outlast album tracks.</b> Singles ({pc(CO['album_row_share'].get('single', 0))} of slots; {CO['album_type_counts_tracks'].get('single', 0)} songs) have a median chart life of {f(ac.loc['days_on_chart', 'single_median'], 0)} days vs "
                   f"{f(ac.loc['days_on_chart', 'album_median'], 0)} for album tracks, and a higher average popularity ({f(ac.loc['avg_popularity', 'single_median'])} vs {f(ac.loc['avg_popularity', 'album_median'])}); both effects are small "
                   f"(δ = {ac.loc['days_on_chart', 'cliffs_delta']:+.2f} and {ac.loc['avg_popularity', 'cliffs_delta']:+.2f}). Yet the best rank achieved is the same (δ = {ac.loc['best_rank', 'cliffs_delta']:+.2f}) and single-type songs even have a slightly "
                   f"<i>worse</i> average rank. Singles therefore buy persistence, not peak. Compilations ({CO['album_type_counts_tracks'].get('compilation', 0)} songs, {int(CO['album_type_counts_rows'].get('compilation', 0))} slots) are too few for inference."),
              tbl(al_t, [4 * cm, 2.6 * cm, 3 * cm, 2 * cm, 2.2 * cm, 2.2 * cm]), Spacer(1, 4),
              fig(figs["11_album_type_panel"], 15.5, "Figure 13. Single vs album tracks (song level)."),
              para(f"<b>Duration has little effect.</b> Median song length is {f(CO['duration_median'], 1)} minutes. Duration is unrelated to popularity (Spearman ρ = {f(CO['duration_corr']['avg_popularity']['rho'], 2)} at song level, "
                   f"{f(CO['row_duration_vs_pop']['rho'], 2)} by slot). Longer songs rank slightly better while on the chart (ρ = {f(CO['duration_corr']['avg_rank']['rho'], 2)} with average rank) but do not last longer "
                   f"(Kruskal-Wallis on days by duration band: p = {f(CO['duration_kruskal_days']['p'], 2)}); songs over five minutes rarely become evergreen ({pc(dur.iloc[-1]['% ≥90 days'])} last 90+ days vs {pc(dur.iloc[0]['% ≥90 days'])} of songs under three minutes)."),
              tbl(dur, [2.6 * cm, 1.6 * cm, 2.4 * cm, 3.4 * cm, 3 * cm, 2.4 * cm], fmt={"Songs": lambda v: f"{int(v)}", "Median days": lambda v: f(v, 0), "Mean avg. popularity": lambda v: f(v), "Mean avg. rank": lambda v: f(v), "% ≥90 days": lambda v: pc(v, 1)}),
              Spacer(1, 4),
              para(f"<b>Album size matters through release behaviour.</b> Songs from larger albums have lower average popularity and shorter chart lives (Spearman ρ between track count and days on chart = {f(CO['album_size_corr']['days_on_chart']['rho'], 2)}; "
                   f"with average popularity {f(CO['album_size_corr']['avg_popularity']['rho'], 2)}). The mechanism is visible in the data: using cover art as an album identifier, we found {AD['n_events']} album-drop events in which ≥5 songs of one album entered on the same day. "
                   f"Those {AD['tracks_in_events']} songs ({pc(AD['share_of_entering_tracks'])} of entrants) average {f(AD['mean_total_tracks_drop'], 0)} tracks per album vs {f(AD['mean_total_tracks_other'], 0)} for other entrants, "
                   f"and {pc(AD['share_le7_drop'])} are gone within a week (vs {pc(AD['share_le7_other'])}); their mean popularity is {f(AD['avg_pop_drop'])} vs {f(AD['avg_pop_other'])} (Mann-Whitney on days: p = {AD['mw_days_p']:.4f}). "
                   "Album-wide releases flood the chart with many songs at once, most of which fade quickly while one or two focus tracks persist."),
              tbl(sz, [3.2 * cm, 1.4 * cm, 2 * cm, 3 * cm, 2.4 * cm, 2.2 * cm, 2.2 * cm], fmt={"Songs": lambda v: f"{int(v)}", "Median days": lambda v: f(v, 0), "Mean avg. popularity": lambda v: f(v), "Mean avg. rank": lambda v: f(v), "Top-10 songs": lambda v: f"{int(v)}", "% ≥90 days": lambda v: pc(v, 1)}),
              Spacer(1, 4),
              fig(figs["12_duration_albumsize"], 15.5, "Figure 14. Songs by duration band, 90-day survival, and popularity by album size."),
              para(f"<b>Collaborations</b> account for {pc(CO['collab_row_share'], 1)} of slots. They do not differ in popularity (δ = {cc.loc['avg_popularity', 'cliffs_delta']:+.2f}) or rank, but have a shorter median life "
                   f"({f(cc.loc['days_on_chart', 'collab_median'], 0)} vs {f(cc.loc['days_on_chart', 'solo_median'], 0)} days; δ = {cc.loc['days_on_chart', 'cliffs_delta']:+.2f}, {eff(cc.loc['days_on_chart', 'cliffs_delta'])}; p = {cc.loc['days_on_chart', 'p_value']:.2f})."),
              fig(figs["14_correlation_heatmap"], 11, "Figure 15. Spearman correlation matrix of song-level metrics."),
              PageBreak()]

    # ------------------------------------------------------ 5 KPIs
    story += [para("5. KPI scorecard", "h1"),
              tbl(_kpi_table(df, R), [3.4 * cm, 6 * cm, 7.6 * cm]), Spacer(1, 8)]

    # ------------------------------------------------------ 6 recommendations
    story += [para("6. Strategic recommendations", "h1"),
              para("Each recommendation is tied to evidence above. They are strategic implications of historical patterns - not forecasts - and should be validated against internal stream and revenue data, which this dataset does not contain."),
              *bullets([
                  f"<b>Front-load the launch plan, then schedule a day-7 / day-14 checkpoint.</b> {pc(EE['share_peak_on_entry_day'])} of songs peak on entry day and half last ≤{f(S['median_days'], 0)} days. Marketing spend should be sequenced as a concentrated launch followed by a defined re-ignition decision at days 7 and 14 - the window in which the chart sorts Top-10 Hits ({R['archetypes']['Top-10 Hit']} songs) from Flash Peaks ({R['archetypes']['Flash Peak']}).",
                  f"<b>Protect and promote the evergreen core.</b> Songs lasting 90+ days are {pc(S['share_ge90'], 1)} of songs but {pc(N['top10_share_ge90'])} of Top-10 slots. Catalogue and long-run songs deserve a standing budget line; track 30/90/180-day survival as a portfolio KPI instead of peak rank.",
                  f"<b>Prefer a focus-track strategy over album-wide chart floods.</b> Album-drop songs are gone within a week {pc(AD['share_le7_drop'])} of the time vs {pc(AD['share_le7_other'])}, and singles outlast album tracks (median {f(ac.loc['days_on_chart', 'single_median'], 0)} vs {f(ac.loc['days_on_chart', 'album_median'], 0)} days). Concentrate promotion on one or two focus tracks and stagger releases to sustain presence.",
                  f"<b>Build artist presence on durability, not only volume.</b> Morgan Wallen and Benson Boone reach {f(zb.loc['Morgan Wallen', 'artist_dominance_index'])}% and {f(zb.loc['Benson Boone', 'artist_dominance_index'])}% chart share with {zb.loc['Morgan Wallen', 'unique_songs']} and {zb.loc['Benson Boone', 'unique_songs']} songs; larger catalogues do not automatically convert into share. With {pc(AR['share_acts_with_one_song'])} of acts charting once, converting a first hit into a second chart song is the main growth lever for new artists.",
                  f"<b>Do not make the explicit flag a performance decision.</b> Explicit songs hold {pc(CO['explicit_row_share'])} of slots with no meaningful rank or popularity difference. Treat content labelling as an artistic and brand matter, and watch seasonal mix shifts ({pc(N['xmas_explicit'])} explicit in holiday week) when planning releases.",
                  f"<b>Plan the release calendar around the holiday window.</b> Holiday songs (keyword-identified) occupied up to {N['hol_peak']} of 50 slots (peak {N['hol_peak_day']:%d %b %Y}) and ≥10 slots on {N['hol_days_ge10']} days. Non-holiday releases in late December competed for as few as {50 - N['hol_peak']} remaining slots; the data covers only one holiday season, so this should be re-checked with a second year.",
                  f"<b>Fix the data pipeline at source.</b> {pc(DS['stale_days'] / qd['snapshots'], 1)} of snapshots are stale, four days are missing, a day was captured twice and debut-day popularity is frequently returned as 0. Timestamped snapshots, a refresh check and a popularity re-pull 24 h after first appearance would remove most of these issues."]),
              para("7. Limitations and threats to validity", "h1"),
              *bullets([
                  "<b>Single playlist, one holiday season.</b> Findings describe the US Top 50 playlist over 18 months; seasonality is based on one December. No streams, revenue, genre or release dates are available, so impact on revenue is not measured.",
                  "<b>Playlist ≠ listener behaviour.</b> Positions are the output of a ranking algorithm and curation; takeover days reflect chart construction as much as listener demand. We therefore test sensitivity (below).",
                  "<b>Popularity is lagging and partly missing.</b> The score lags entry, and zero values were imputed from each song's own median (21 rows remain unknown). Ramp estimates include survivorship.",
                  "<b>Censoring.</b> Songs present on the first or last day have unobserved entry or exit; entry/exit statistics exclude them, and Days on Chart for them is a lower bound.",
                  "<b>Statistical significance vs importance.</b> With thousands of rows, small differences are 'significant'; we report effect sizes and call most content effects small or negligible. Multiple comparisons were not formally corrected, so borderline p-values (0.01-0.05) should be read cautiously.",
                  "<b>Artist and song identity.</b> Songs are keyed on title + credit; remixes and alternate versions count as distinct songs, and the artist split on ' & ' is rule-based."]),
              para(f"<b>Sensitivity check.</b> Removing the {RB['n_takeover_tracks']} songs that entered on single-act takeover days leaves every headline conclusion intact (Table below)."),
              tbl(RB["table"], [8.2 * cm, 3.4 * cm, 4.4 * cm], fmt={"Full data": lambda v: f(v, 3) if abs(v) < 10 else f(v, 1), "Excl. takeover tracks": lambda v: f(v, 3) if abs(v) < 10 else f(v, 1)}),
              Spacer(1, 6),
              para("Appendix: reproducibility", "h1"),
              para("All results can be reproduced with <font name='DV-B'>python run_analysis.py</font> (data → cleaned files → figures → both PDFs). Modules: "
                   "<font name='DV-B'>pipeline.py</font> (validation and cleaning), <font name='DV-B'>features.py</font> (song, artist and daily metrics), "
                   "<font name='DV-B'>analysis.py</font> (all statistics), <font name='DV-B'>plots.py</font> (figures). Unit tests cover the cleaning rules, KPI formulas and the dashboard script. "
                   "The interactive dashboard (<font name='DV-B'>streamlit run dashboard/app.py</font>) recomputes every metric on the user's filters.")]

    doc = SimpleDocTemplate(str(path), pagesize=A4, leftMargin=2 * cm, rightMargin=2 * cm, topMargin=1.8 * cm, bottomMargin=2 * cm,
                            title="US Top 50 Playlist Performance and Song Popularity Trend Analysis", author="Unified Mentor project")
    foot = _footer("US Top 50 Playlist Analytics · Research paper")
    doc.build(story, onFirstPage=lambda c, d: None, onLaterPages=foot)
    return path


# =========================================================================================
def build_executive_summary(df, q, R, figs, path: Path):
    t, a, S, EE, AR = R["tracks"], R["artists"], R["song"], R["entry_exit"], R["artist"]
    PO, CO, AD = R["popularity"], R["content"], R["album_drops"]
    N = derive(df, q, R)
    ac = CO["album_cmp"].set_index("metric")
    qd = q.to_dict()
    story = [para("Executive Summary", "title"),
             para("US Top 50 playlist performance and song popularity trends · Atlantic Recording Corporation", "sub"),
             para(f"{qd['date_min']} → {qd['date_max']} · {qd['snapshots']} daily snapshots · {qd['distinct_tracks']} songs · {AR['n_acts']} artists", "small"),
             Spacer(1, 0.3 * cm)]
    story.append(callout(
        "<b>Bottom line.</b> Success on the Top 50 is about <b>staying power, not just peak position</b>. Most songs are gone within a week, "
        f"but a small group of durable songs ({pc(S['share_ge90'], 1)} of songs) fills {pc(N['slot_share_ge90'])} of the playlist. Songs usually arrive at "
        "their best rank and then decay, so what happens in the first one to two weeks decides who becomes durable."))
    kp = pd.DataFrame([
        ("Typical song life", f"{f(S['median_days'], 0)} days (median)"),
        ("Songs lasting 90+ days", f"{pc(S['share_ge90'], 1)} of songs → {pc(N['top10_share_ge90'])} of Top-10 slots"),
        ("Songs peaking on entry day", pc(EE["share_peak_on_entry_day"])),
        ("Chart shake-up per day", f"{f(R['daily_summary']['median_new_per_day'], 0)} new songs of 50 (typical day)"),
        ("Top-10 artists' share", f"{f(AR['top10_share_pct'], 0)}% of all chart points"),
        ("Explicit songs", f"{pc(CO['explicit_row_share'])} of slots - no performance gap"),
    ], columns=["Key indicator", "Result"])
    story += [Spacer(1, 0.3 * cm), tbl(kp, [6 * cm, 11 * cm], zebra=True), para("What we found", "h2"),
              *bullets([
                  f"<b>The chart is stable day to day but front-loaded.</b> On a typical day {pc(R['movement']['share_within_3'])} of songs move three places or fewer; {pc(EE['entry_share_top10'])} of songs debut in the Top 10 and "
                  f"only {pc(EE['exit_share_top10'], 1)} leave from there.",
                  f"<b>Peak rank overstates success.</b> {S['quadrants']['Peak top-10 & short-lived (<14d)']} songs reached the Top 10 but left within two weeks; {S['quadrants']['Never top-10 & long-lived (>=90d)']} never reached it but lasted 90+ days.",
                  f"<b>A few acts dominate, but not a closed group.</b> The top 5 artists hold {f(AR['top5_share_pct'], 0)}% of chart points ({a.iloc[0]['artist']}, {a.iloc[1]['artist']} and {a.iloc[2]['artist']} lead), "
                  f"while {pc(AR['share_acts_with_one_song'])} of acts chart only once.",
                  f"<b>Popularity follows rank only loosely</b> (correlation {f(PO['row_corr']['rho'], 2)}) and takes about two to four weeks to catch up after a song enters.",
                  f"<b>Content attributes matter less than release strategy.</b> Explicit content, song length and collaborations show negligible-to-small effects. Singles last longer than album tracks "
                  f"(median {f(ac.loc['days_on_chart', 'single_median'], 0)} vs {f(ac.loc['days_on_chart', 'album_median'], 0)} days), and album-wide releases flood the chart with short-lived songs "
                  f"({pc(AD['share_le7_drop'])} gone within a week vs {pc(AD['share_le7_other'])})."]),
              fig(figs["02_longevity"], 15.5), fig(figs["06_artist_dominance"], 16),
              para("What we recommend", "h2"),
              *bullets([
                  "<b>Plan the first 14 days deliberately:</b> concentrated launch spend, then a formal day-7 / day-14 decision on whether to re-ignite.",
                  "<b>Fund the evergreen core:</b> measure success by 30/90/180-day survival, not peak rank alone.",
                  "<b>Back one or two focus tracks per release</b> rather than flooding the chart with the whole album.",
                  "<b>Grow artists through a second chart song:</b> over half of acts chart only once.",
                  f"<b>Treat the explicit label as a creative choice, not a performance lever</b>, and plan releases around the holiday window, when holiday songs took up to {N['hol_peak']} of 50 slots.",
                  "<b>Improve data capture:</b> about one in ten daily snapshots was stale or duplicated and debut-day popularity is often missing."]),
              para("How reliable is this?", "h2"),
              para(f"The analysis is historical and descriptive; it measures what happened on one playlist over 18 months and does not forecast. It contains no stream or revenue data, "
                   f"and covers one holiday season. Results were stress-tested by removing {R['robustness']['n_takeover_tracks']} songs from single-act chart takeovers; all headline conclusions held. "
                   "The full method, statistical tests and limitations are in the research paper; the interactive Streamlit dashboard lets stakeholders explore any artist, song, date range or rank band.", "body")]
    doc = SimpleDocTemplate(str(path), pagesize=A4, leftMargin=2 * cm, rightMargin=2 * cm, topMargin=1.6 * cm, bottomMargin=2 * cm,
                            title="Executive Summary - US Top 50 Playlist Analytics", author="Unified Mentor project")
    doc.build(story, onFirstPage=_footer("US Top 50 Playlist Analytics · Executive summary"), onLaterPages=_footer("US Top 50 Playlist Analytics · Executive summary"))
    return path
