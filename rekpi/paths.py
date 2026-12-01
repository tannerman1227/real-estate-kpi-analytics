"""Repository paths. All commands assume the working directory is the repo root."""

from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
DATA = ROOT / "data"
RAW = DATA / "raw"
CONTROL = DATA / "control"
WAREHOUSE = DATA / "warehouse" / "rekpi.duckdb"
SEEDS = ROOT / "seeds"
SQL = ROOT / "sql"
METRICS = ROOT / "metrics" / "kpi_catalog.yml"
OUTPUTS = ROOT / "outputs"
ANALYSIS = OUTPUTS / "analysis"
REVIEW = OUTPUTS / "review_queue"
DOCS = ROOT / "docs"
IMAGES = DOCS / "images"
POWERBI = ROOT / "powerbi"
POWERBI_DATA = POWERBI / "data"
TESTS = ROOT / "tests"
EVALS = TESTS / "eval_questions.yml"
