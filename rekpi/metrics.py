"""KPI catalog: the only formulas the agent and the dictionary are allowed to use."""

from __future__ import annotations

from pathlib import Path

import duckdb
import yaml

from rekpi.paths import DOCS, METRICS

ALLOWED_VIEWS = {
    "analytics.vw_homebuilding_monthly",
    "analytics.vw_leasing_monthly",
    "analytics.vw_land_monthly",
    "analytics.vw_finance_monthly",
    "analytics.vw_gl_monthly",
    "analytics.vw_anomaly_flag",
}
IDENT = r"^[a-z_]+$"


def load_catalog(path: Path | None = None) -> dict:
    catalog = yaml.safe_load((path or METRICS).read_text())
    ids = [kpi["id"] for kpi in catalog["kpis"]]
    if len(ids) != len(set(ids)):
        raise ValueError("Duplicate KPI ids in the catalog.")
    for kpi in catalog["kpis"]:
        if kpi["source_view"] not in ALLOWED_VIEWS:
            raise ValueError(f"{kpi['id']} points at a view the agent cannot use.")
        for field in ("numerator", "denominator", "column", "actual_column", "budget_column"):
            if field in kpi and not _safe_ident(kpi[field]):
                raise ValueError(f"{kpi['id']} has an unsafe column {kpi[field]}.")
    return catalog


def _safe_ident(name: str) -> bool:
    return name.replace("_", "a").isalpha() and name.islower()


def kpi_by_id(catalog: dict, kpi_id: str) -> dict:
    for kpi in catalog["kpis"]:
        if kpi["id"] == kpi_id:
            return kpi
    raise KeyError(kpi_id)


def compile_sql(kpi: dict, *, entity_codes: list[str], start: str, end: str, community_code: str | None = None, metro: str | None = None) -> tuple[str, list]:
    """Return a parameterized statement. Identifiers come from the catalog only."""
    view = kpi["source_view"]
    if view not in ALLOWED_VIEWS or not view.startswith("analytics.vw_"):
        raise ValueError("Refusing to compile SQL against an unapproved relation.")
    where = ["month_start >= ?", "month_start < ?"]
    params: list = [start, end]
    if entity_codes:
        where.append("entity_code IN (" + ", ".join("?" for _ in entity_codes) + ")")
        params.extend(entity_codes)
    if community_code:
        where.append("community_code = ?")
        params.append(community_code)
    if metro:
        where.append("metro = ?")
        params.append(metro)
    predicate = " AND ".join(where)
    aggregation = kpi["aggregation"]
    if aggregation == "ratio_of_sums":
        num, den = kpi["numerator"], kpi["denominator"]
        sql = f"""
            SELECT
                SUM({num}) AS numerator,
                SUM({den}) AS denominator,
                SUM({num}) * 1.0 / NULLIF(SUM({den}), 0) AS value,
                COUNT(*) AS row_count
            FROM {view}
            WHERE {predicate}
        """
    elif aggregation == "sum":
        column = kpi["column"]
        sql = f"""
            SELECT
                SUM({column}) AS numerator,
                NULL AS denominator,
                SUM({column}) AS value,
                COUNT(*) AS row_count
            FROM {view}
            WHERE {predicate}
        """
    elif aggregation == "end_of_period_sum":
        column = kpi["column"]
        sql = f"""
            WITH windowed AS (
                SELECT {column} AS measure_value, month_start
                FROM {view}
                WHERE {predicate}
            )
            SELECT
                SUM(measure_value) AS numerator,
                NULL AS denominator,
                SUM(measure_value) AS value,
                COUNT(*) AS row_count
            FROM windowed
            WHERE month_start = (SELECT MAX(month_start) FROM windowed)
        """
    elif aggregation == "variance_pct":
        actual, budget = kpi["actual_column"], kpi["budget_column"]
        sql = f"""
            SELECT
                SUM(CASE WHEN {budget} IS NOT NULL THEN {actual} END) AS numerator,
                SUM({budget}) AS denominator,
                (
                    SUM(CASE WHEN {budget} IS NOT NULL THEN {actual} END) - SUM({budget})
                ) * 1.0 / NULLIF(SUM({budget}), 0) AS value,
                COUNT(*) AS row_count,
                SUM(CASE WHEN {budget} IS NULL THEN 1 ELSE 0 END) AS incomplete_budget_rows
            FROM {view}
            WHERE {predicate}
        """
    else:
        raise ValueError(f"Unknown aggregation {aggregation}")
    return sql, params


def run_kpi(con: duckdb.DuckDBPyConnection, kpi: dict, **filters) -> dict:
    sql, params = compile_sql(kpi, **filters)
    row = con.execute(sql, params).fetchone()
    columns = [item[0] for item in con.description]
    result = dict(zip(columns, row))
    result["sql"] = sql.strip()
    result["params"] = params
    result["kpi_id"] = kpi["id"]
    return result


def format_value(kpi: dict, value) -> str:
    if value is None:
        return "n/a"
    number = float(value)
    kind = kpi["format"]
    decimals = int(kpi.get("decimals", 0))
    if kind == "percent":
        return f"{number * 100:.{decimals}f}%"
    if kind == "currency":
        sign = "-" if number < 0 else ""
        return f"{sign}${abs(number):,.{decimals}f}"
    if kind == "integer":
        return f"{number:,.0f}"
    return f"{number:,.{decimals}f}"


def write_dictionary(catalog: dict | None = None, path: Path | None = None) -> Path:
    catalog = catalog or load_catalog()
    target = path or (DOCS / "kpi_dictionary.md")
    target.parent.mkdir(parents=True, exist_ok=True)
    lines = [
        "# KPI dictionary",
        "",
        "Generated from `metrics/kpi_catalog.yml`. Do not edit the numbers or formulas here by hand.",
        "",
        f"Catalog owner: {catalog['catalog_owner']}. As-of date for this dataset: {catalog['as_of']}.",
        "",
        "Rates are ratios of sums. Backlog metrics are the last month in the requested period, not a sum across months.",
        "",
    ]
    for kpi in catalog["kpis"]:
        roles = ", ".join(kpi["access_roles"])
        lines.extend(
            [
                f"## {kpi['name']}",
                "",
                f"- Id: `{kpi['id']}`",
                f"- Division: {kpi['division']}",
                f"- Grain: {kpi['grain']}",
                f"- Owner: {kpi['owner']}",
                f"- Source view: `{kpi['source_view']}`",
                f"- Aggregation: `{kpi['aggregation']}`",
                f"- Formula: `{kpi['formula_plain']}`",
                f"- Format: {kpi['format']}",
                f"- Polarity: {kpi['polarity']}",
                f"- Roles: {roles}",
                f"- Aliases the agent recognizes: {', '.join(kpi['aliases'])}",
                "",
                kpi["definition"].strip(),
                "",
                "Caveats: " + kpi["caveats"].strip(),
                "",
            ]
        )
    target.write_text("\n".join(lines))
    return target


def write_source_to_target(path: Path | None = None) -> Path:
    target = path or (DOCS / "source_to_target.md")
    rows = [
        ("src_contract", "contract_id grain after dedup on extract_ts", "staging.contract_accepted", "Latest row per contract_id. Incentive stored as a positive reduction. Status taken from dates, not the free-text label.", "Quarantine unmapped community and cancel-after-close. Duplicates removed."),
        ("src_lot_release", "community + release date", "staging.lot_release", "Codes conformed through the crosswalk.", "Releases add to lots offered in the release month."),
        ("src_rent_snapshot", "property + month", "staging.rent_snapshot", "Dedup after the crosswalk, latest extract_ts wins.", "The earlier Sagewood June 2025 occupancy is dropped."),
        ("src_lease_event", "lease event", "staging.lease_event", "Prior and new rent, new lease or renewal.", "Trade-out uses both event types."),
        ("src_delinquency", "property + month", "staging.delinquency", "Balance and billed rent.", "Tied to the rent snapshot on property and month."),
        ("src_lead_week", "community + week + channel", "mart.fact_lead_week", "Week starts on Monday. Partial week of 2026-11-30 is not generated.", "Rolled to month on the week-start date for conversion KPIs."),
        ("src_land_month", "project + month", "mart.fact_land_month", "Deliveries, cost, intercompany revenue.", "Not a monthly tie to homebuilding releases."),
        ("src_gl_actual", "entity + community + account + month", "mart.fact_gl_month", "Home closings use the day-27 cutoff. Leasing actuals equal the rent snapshot.", "Orphan contracts are not posted."),
        ("src_gl_budget", "entity + community + account + month", "staging.gl_budget", "Scale rule nulls a budget under 2% of the typical budget.", "Knox Street 4300 in 2025-04 is nulled, not imputed."),
        ("seeds/community.csv", "conformed community", "mart.dim_community", "Shared by homebuilding, land, and living.", "Opening lots are the 2024-01-01 stock."),
        ("seeds/*_crosswalk.csv", "source code", "staging joins", "Stewarded map from messy codes to entity, community, and status.", "Match is case-insensitive and unique on the uppercased code."),
        ("staging.contract_accepted + releases", "community-month", "mart.fact_homebuilding_month", "Inventory, sales, closings, backlog, margin, cycle time.", "Must match data/control/homebuilding_month.csv."),
        ("mart facts + dims", "conformed", "analytics.vw_*", "The only relations the agent can query.", "Documented in the KPI catalog."),
    ]
    lines = [
        "# Source to target",
        "",
        "Synthetic extracts for Mesquite Range Partners. The control files in `data/control` are computed from the clean simulation before defects are written into `data/raw`.",
        "",
        "| Source | Grain | Target | Rule | Defect the rule is there to catch |",
        "| --- | --- | --- | --- | --- |",
    ]
    for source, grain, dest, rule, defect in rows:
        lines.append(f"| `{source}` | {grain} | `{dest}` | {rule} | {defect} |")
    lines.extend(
        [
            "",
            "## Home closing revenue bridge",
            "",
            "Event-dated closing revenue and GL account 4100 differ only by the cutoff rule.",
            "",
            "- Closings dated the 27th through month-end are recognized in the next GL month.",
            "- November 2026 dollars that roll into December are in transit. December books are not in the extract.",
            "- Quarantined contracts (unmapped community, cancel date after close date) are in neither the fact nor the GL.",
            "- `analytics.vw_home_gl_bridge` is the tie-out. `gl_revenue` must equal `event_revenue - shifted_out_revenue + shifted_in_revenue`.",
            "",
            "## What is conformed",
            "",
            "Entity, community, and date are conformed dimensions. Homebuilding, land, and living facts all join to them. Account 4210 is marked `consolidation = intercompany` so a consolidated revenue total can exclude it.",
            "",
        ]
    )
    target.write_text("\n".join(lines))
    return target
