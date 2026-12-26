"""Where files live. Everything is relative to the project folder."""

from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
RAW = ROOT / "data" / "raw"
REFERENCE = ROOT / "data" / "reference"
BUILT = ROOT / "data" / "built"  # not in git
STUDY = ROOT / "data" / "study"  # counts per community and simplified boundaries, kept in git
RESULTS = ROOT / "results"
SQL = ROOT / "sql"
DATABASE = BUILT / "territory.duckdb"
