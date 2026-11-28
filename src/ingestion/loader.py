
import csv
from pathlib import Path


PROJECT_ROOT = Path(__file__).resolve().parents[2]
SOURCES_FILE = PROJECT_ROOT / "data" / "sources.csv"


def load_sources():
    """Load source metadata from the CSV catalogue."""

    with open(SOURCES_FILE, "r", encoding="utf-8-sig", newline="") as file:
        reader = csv.DictReader(file)
        sources = list(reader)

    return sources
