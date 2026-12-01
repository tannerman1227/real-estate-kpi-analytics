"""Load synthetic extracts and build the staging, mart, and analytics layers."""

from __future__ import annotations

from pathlib import Path

import duckdb

from rekpi.paths import CONTROL, RAW, SEEDS, SQL, WAREHOUSE


def _split_sql(script: str) -> list[str]:
    lines = []
    for line in script.splitlines():
        stripped = line.strip()
        if stripped.startswith("--"):
            continue
        lines.append(line)
    return [part.strip() for part in "\n".join(lines).split(";") if part.strip()]


def connect(path: Path | None = None) -> duckdb.DuckDBPyConnection:
    database = path or WAREHOUSE
    database.parent.mkdir(parents=True, exist_ok=True)
    return duckdb.connect(str(database))


def _load_csv_tree(con: duckdb.DuckDBPyConnection, schema: str, folder: Path, prefix: str | None = None) -> None:
    con.execute(f"CREATE SCHEMA IF NOT EXISTS {schema}")
    for csv_path in sorted(folder.glob("*.csv")):
        if prefix and not csv_path.stem.startswith(prefix):
            continue
        table = csv_path.stem
        if table.startswith("src_"):
            table = csv_path.stem  # keep the src_ name
        con.execute(
            f"CREATE OR REPLACE TABLE {schema}.{table} AS "
            "SELECT * FROM read_csv(?, header = true, all_varchar = true)",
            [str(csv_path)],
        )


def build(database: Path | None = None) -> duckdb.DuckDBPyConnection:
    con = connect(database)
    for schema in ("raw", "seeds", "staging", "mart", "analytics"):
        con.execute(f"CREATE SCHEMA IF NOT EXISTS {schema}")
    _load_csv_tree(con, "raw", RAW, prefix="src_")
    _load_csv_tree(con, "seeds", SEEDS)
    for folder in ("10_staging", "20_marts", "30_analytics"):
        for script in sorted((SQL / folder).glob("*.sql")):
            for statement in _split_sql(script.read_text()):
                try:
                    con.execute(statement)
                except Exception as exc:  # noqa: BLE001 - surface the failing file
                    raise RuntimeError(f"{script.name} failed:\n{statement[:500]}\n{exc}") from exc
    # Control totals stay beside the mart for reconciliation. They are not an
    # approved agent view.
    con.execute(
        "CREATE OR REPLACE TABLE staging.control_homebuilding_month AS "
        "SELECT * FROM read_csv(?, header = true, all_varchar = true)",
        [str(CONTROL / "homebuilding_month.csv")],
    )
    con.execute(
        "CREATE OR REPLACE TABLE staging.control_home_gl_bridge AS "
        "SELECT * FROM read_csv(?, header = true, all_varchar = true)",
        [str(CONTROL / "home_gl_bridge.csv")],
    )
    con.execute(
        "CREATE OR REPLACE TABLE staging.control_leasing_month AS "
        "SELECT * FROM read_csv(?, header = true, all_varchar = true)",
        [str(CONTROL / "leasing_month.csv")],
    )
    return con
