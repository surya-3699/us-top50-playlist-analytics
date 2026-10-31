"""Central configuration: paths and analytical constants."""
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
RAW_CSV = ROOT / "data" / "raw" / "Atlantic_United_States.csv"
PROCESSED_DIR = ROOT / "data" / "processed"
REPORTS_DIR = ROOT / "reports"
FIG_DIR = REPORTS_DIR / "figures"

DATE_FORMAT = "%d-%m-%Y"          # raw file stores dates as dd-mm-yyyy
CHART_SIZE = 50                    # Top 50 playlist
REQUIRED_COLUMNS = [
    "date", "position", "song", "artist", "popularity", "duration_ms",
    "album_type", "total_tracks", "is_explicit", "album_cover_url",
]

# Artist strings that contain a delimiter (" & " or ",") but are ONE act.
PROTECTED_ACTS = [
    "Earth, Wind & Fire",
    "Richy Mitch & The Coal Miners",
    'Bobby "Boris" Pickett & The Crypt-Kickers',
    "Tyler, The Creator",
    "Daryl Hall & John Oates",
]

MIN_DAYS_FOR_VOLATILITY = 7        # std of rank needs a minimum sample
MIN_DAYS_FOR_TREND = 14            # popularity slope needs a minimum sample
ROLLING_WINDOW = 7                 # popularity trend score window (days)
LONG_RUN_DAYS = 90                 # "evergreen" threshold
SLOW_DECLINE_MIN_DAYS = 30

TIERS = [("Top 10", 1, 10), ("Top 11-20", 11, 20), ("Top 21-50", 21, 50)]
DURATION_BINS = [0, 3, 4, 5, 60]
DURATION_LABELS = ["< 3 min", "3-4 min", "4-5 min", "> 5 min"]
ALBUM_SIZE_BINS = [0, 1, 5, 15, 200]
ALBUM_SIZE_LABELS = ["1 (single)", "2-5 (EP/short)", "6-15", "16+ (deluxe/long)"]
