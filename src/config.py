"""Central configuration and single source of truth for paths and business definitions."""

from pathlib import Path
import json

PROJECT_ROOT = Path(__file__).resolve().parent.parent
DATA_DIR = PROJECT_ROOT / "data"
RAW_DIR = DATA_DIR / "raw"
PROCESSED_DIR = DATA_DIR / "processed"
SQL_DIR = PROJECT_ROOT / "sql"
REPORTS_DIR = PROJECT_ROOT / "reports"
DB_PATH = PROCESSED_DIR / "zippto_night_owl.db"

# Business timeline constants (Asia/Kolkata)
TIMEZONE = "Asia/Kolkata"
DATASET_START_IST = "2026-08-03 00:00:00"
LAUNCH_TIMESTAMP_IST = "2026-09-28 00:00:00"  # Week 9 Monday 00:00 IST
DATASET_END_DATE_IST = "2026-11-22"  # End of Week 16 Sunday

# Night window: 00:00 <= hour_ist < 04:00
NIGHT_START_HOUR = 0
NIGHT_END_HOUR = 4  # exclusive

# Canonical city mapping covering all observed variants
CITY_MAPPING = {
    "bengaluru": "Bengaluru",
    "bangalore": "Bengaluru",
    "blr": "Bengaluru",
    "mumbai": "Mumbai",
    "bombay": "Mumbai",
    "mum": "Mumbai",
    "gurugram": "Gurugram",
    "gurgaon": "Gurugram",
    "ggn": "Gurugram",
    "hyderabad": "Hyderabad",
    "hyd": "Hyderabad",
}

CANONICAL_CITIES = ["Bengaluru", "Mumbai", "Gurugram", "Hyderabad"]


def load_cost_sheet(raw_dir: Path = RAW_DIR) -> dict:
    """Load unit economics cost parameters from cost_sheet.json."""
    with open(raw_dir / "cost_sheet.json", "r", encoding="utf-8") as f:
        return json.load(f)


def ensure_dirs() -> None:
    """Create required output directories if they do not exist."""
    PROCESSED_DIR.mkdir(parents=True, exist_ok=True)
    REPORTS_DIR.mkdir(parents=True, exist_ok=True)
