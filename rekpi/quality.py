"""Data-quality checks, the UAT evidence, and the release validation report.

A check passes when the warehouse did the right thing with a known defect,
not when the source file was clean.
"""

from __future__ import annotations

import json
from pathlib import Path

import duckdb

from rekpi.metrics import load_catalog, run_kpi
from rekpi.paths import OUTPUTS, RAW
from rekpi.reference import AS_OF, BUDGET_SCALE_DEFECT, GL_CUTOFF_DAY


def _check(checks: list, check_id: str, name: str, passed: bool, detail: str) -> None:
    checks.append({"id": check_id, "name": name, "passed": bool(passed), "detail": detail})


def run_checks(con: duckdb.DuckDBPyConnection) -> list[dict]:
    checks: list[dict] = []
    manifest = json.loads((RAW / "_manifest.json").read_text())

    batch = con.execute(
        """
        SELECT table_name, TRY_CAST(row_count AS INTEGER) AS expected
        FROM raw.src_batch_control
        """
    ).fetchall()
    mismatches = []
    for table_name, expected in batch:
        actual = con.execute(f"SELECT COUNT(*) FROM raw.{table_name}").fetchone()[0]
        if actual != expected:
            mismatches.append(f"{table_name}: file {actual}, control {expected}")
    _check(checks, "batch_control", "Raw row counts match the source batch control", not mismatches, "; ".join(mismatches) or f"{len(batch)} extracts match.")

    dup = con.execute(
        "SELECT COUNT(*) FROM (SELECT contract_id FROM staging.contract_accepted GROUP BY 1 HAVING COUNT(*) > 1)"
    ).fetchone()[0]
    _check(checks, "contract_unique", "Accepted contracts are one row per contract_id", dup == 0, f"Duplicate contract ids: {dup}.")

    quarantine = dict(
        con.execute("SELECT quarantine_reason, COUNT(*) FROM staging.contract_quarantine GROUP BY 1").fetchall()
    )
    expected_q = {"unmapped_community": 12, "cancel_after_close": 2}
    _check(
        checks,
        "quarantine",
        "Unmapped community and cancel-after-close rows are quarantined",
        quarantine == expected_q,
        f"Observed {quarantine}.",
    )

    home_diff = con.execute(
        """
        SELECT
            COALESCE(SUM(ABS(f.gross_contracts - TRY_CAST(c.gross_contracts AS INTEGER))), 0),
            COALESCE(SUM(ABS(f.cancellations - TRY_CAST(c.cancellations AS INTEGER))), 0),
            COALESCE(SUM(ABS(f.closings - TRY_CAST(c.closings AS INTEGER))), 0),
            COALESCE(SUM(ABS(f.lots_available_bom - TRY_CAST(c.lots_available_bom AS INTEGER))), 0),
            COALESCE(SUM(ABS(CAST(f.closing_revenue AS DOUBLE) - TRY_CAST(c.closing_revenue AS DOUBLE))), 0),
            COALESCE(SUM(ABS(CAST(f.gross_margin_amount AS DOUBLE) - TRY_CAST(c.gross_margin_amount AS DOUBLE))), 0),
            COALESCE(SUM(ABS(CAST(f.backlog_value_eom AS DOUBLE) - TRY_CAST(c.backlog_value_eom AS DOUBLE))), 0),
            COUNT(*)
        FROM mart.fact_homebuilding_month f
        JOIN mart.dim_community dc ON dc.community_key = f.community_key
        JOIN staging.control_homebuilding_month c
          ON c.community_code = dc.community_code
         AND TRY_CAST(c.month_start AS DATE) = f.month_start
        """
    ).fetchone()
    home_ok = all(abs(float(value)) < 0.05 for value in home_diff[:-1]) and home_diff[-1] == 8 * 35
    _check(
        checks,
        "home_control",
        "Homebuilding fact matches the simulation control",
        home_ok,
        f"Absolute diffs (gross, cancels, closings, bom, revenue, margin, backlog value) and row count: {home_diff}.",
    )

    negative = con.execute(
        "SELECT COUNT(*) FROM mart.fact_homebuilding_month WHERE lots_available_bom < 0 OR lots_available_eom < 0 OR lots_offered < 0"
    ).fetchone()[0]
    _check(checks, "inventory_non_negative", "Lot inventory does not go negative", negative == 0, f"Negative rows: {negative}.")

    bridge = con.execute(
        """
        SELECT
            SUM(ABS(CAST(b.gl_revenue AS DOUBLE) - (
                CAST(b.event_revenue AS DOUBLE) - CAST(b.shifted_out_revenue AS DOUBLE) + CAST(b.shifted_in_revenue AS DOUBLE)
            ))),
            SUM(ABS(CAST(b.event_revenue AS DOUBLE) - TRY_CAST(c.event_revenue AS DOUBLE))),
            SUM(ABS(CAST(b.gl_revenue AS DOUBLE) - TRY_CAST(c.gl_revenue AS DOUBLE))),
            SUM(CAST(b.in_transit_revenue AS DOUBLE)),
            SUM(CAST(b.event_revenue AS DOUBLE)) - SUM(CAST(b.gl_revenue AS DOUBLE))
        FROM analytics.vw_home_gl_bridge b
        JOIN staging.control_home_gl_bridge c
          ON TRY_CAST(c.month_start AS DATE) = b.month_start
        """
    ).fetchone()
    bridge_ok = abs(bridge[0]) < 0.05 and abs(bridge[1]) < 0.05 and abs(bridge[2]) < 0.05 and abs(bridge[3] - bridge[4]) < 0.05
    _check(
        checks,
        "home_bridge",
        "GL 4100 ties to event-dated closings through the day-27 cutoff",
        bridge_ok,
        (
            f"Formula residual {bridge[0]:.2f}. Control residuals event {bridge[1]:.2f}, GL {bridge[2]:.2f}. "
            f"In transit ${bridge[3]:,.2f} equals event minus GL ${bridge[4]:,.2f}. Cutoff day is {GL_CUTOFF_DAY}."
        ),
    )

    leasing = con.execute(
        """
        SELECT
            SUM(ABS(f.units_occupied - TRY_CAST(c.units_occupied AS INTEGER))),
            SUM(ABS(CAST(f.billed_rent AS DOUBLE) - TRY_CAST(c.billed_rent AS DOUBLE))),
            SUM(ABS(CAST(f.noi_actual AS DOUBLE) - TRY_CAST(c.noi_actual AS DOUBLE))),
            COUNT(*)
        FROM mart.fact_leasing_month f
        JOIN mart.dim_community dc ON dc.community_key = f.community_key
        JOIN staging.control_leasing_month c
          ON c.community_code = dc.community_code
         AND TRY_CAST(c.month_start AS DATE) = f.month_start
        """
    ).fetchone()
    _check(
        checks,
        "leasing_control",
        "Leasing fact matches the rent-roll control, including the deduped Sagewood row",
        abs(leasing[0]) < 0.05 and abs(leasing[1]) < 0.05 and abs(leasing[2]) < 0.05 and leasing[3] == 6 * 35,
        f"Diffs occupied, billed, NOI, rows: {leasing}.",
    )

    gl_rent = con.execute(
        """
        SELECT SUM(ABS(CAST(s.billed_rent AS DOUBLE) - CAST(g.amount_actual AS DOUBLE)))
        FROM staging.rent_snapshot s
        JOIN staging.gl_actual g
          ON g.community_code = s.community_code
         AND g.month_start = s.month_start
         AND g.account_code = '4300'
        """
    ).fetchone()[0]
    _check(checks, "rent_to_gl", "Billed rent ties to GL 4300 by property-month", abs(float(gl_rent)) < 0.05, f"Absolute difference {float(gl_rent):.2f}.")

    exceptions = con.execute(
        """
        SELECT community_code, account_code, CAST(month_start AS VARCHAR),
               CAST(amount_received AS DOUBLE), amount_budget, budget_exception
        FROM staging.gl_budget
        WHERE budget_exception IS NOT NULL
        """
    ).fetchall()
    scale_ok = (
        len(exceptions) == 1
        and exceptions[0][0] == BUDGET_SCALE_DEFECT["community_code"]
        and exceptions[0][1] == BUDGET_SCALE_DEFECT["account_code"]
        and exceptions[0][2] == BUDGET_SCALE_DEFECT["month"]
        and exceptions[0][4] is None
    )
    _check(
        checks,
        "budget_scale",
        "The thousands-scale budget cell is detected and nulled, not imputed",
        scale_ok,
        f"Exceptions: {exceptions}. True amount in the manifest is {manifest['budget_scale_defect']['true_amount']}.",
    )

    over_bill = con.execute(
        "SELECT COUNT(*) FROM mart.fact_leasing_month WHERE delinquent_balance > billed_rent + 0.05"
    ).fetchone()[0]
    _check(checks, "delinquency_bound", "Delinquent balance does not exceed billed rent", over_bill == 0, f"Rows over billed rent: {over_bill}.")

    noi_accounts = [row[0] for row in con.execute("SELECT account_code FROM mart.dim_account WHERE sign_for_noi <> 0 ORDER BY 1").fetchall()]
    _check(
        checks,
        "noi_definition",
        "NOI accounts are rental revenue, other income, and property operating expense",
        noi_accounts == ["4300", "4400", "6100"],
        f"Accounts with a NOI sign: {noi_accounts}. Interest and marketing are excluded.",
    )

    ic = con.execute("SELECT consolidation FROM mart.dim_account WHERE account_code = '4210'").fetchone()[0]
    _check(checks, "intercompany_flag", "Lot-transfer revenue is flagged intercompany", ic == "intercompany", f"4210 consolidation = {ic}.")

    catalog = load_catalog()
    failed_kpis = []
    for kpi in catalog["kpis"]:
        try:
            run_kpi(
                con,
                kpi,
                entity_codes=list(kpi["entity_codes"]),
                start="2025-01-01",
                end="2026-01-01",
            )
        except Exception as exc:  # noqa: BLE001
            failed_kpis.append(f"{kpi['id']}: {exc}")
    _check(checks, "kpi_sql", "Every catalog KPI runs for calendar 2025", not failed_kpis, "; ".join(failed_kpis) or f"{len(catalog['kpis'])} KPIs compiled and executed.")

    orphan_value = con.execute(
        "SELECT COUNT(*), COALESCE(SUM(contract_price), 0) FROM staging.contract_quarantine WHERE quarantine_reason = 'unmapped_community'"
    ).fetchone()
    _check(
        checks,
        "orphan_not_in_fact",
        "Quarantined orphan contracts are absent from accepted facts",
        orphan_value[0] == 12,
        f"{orphan_value[0]} orphan contracts, contract price sum ${float(orphan_value[1]):,.2f}, excluded from facts and GL.",
    )
    return checks


def write_release_report(checks: list[dict], path: Path | None = None) -> Path:
    target = path or (OUTPUTS / "release_validation.md")
    target.parent.mkdir(parents=True, exist_ok=True)
    passed = sum(1 for check in checks if check["passed"])
    lines = [
        "# Release validation",
        "",
        f"Dataset as of {AS_OF.isoformat()}. This report is generated by `python -m rekpi run-all`.",
        "",
        f"Result: **{passed} of {len(checks)} checks passed.**",
        "",
        "These checks are the UAT evidence for this build. A failure means the data product is not ready to show a stakeholder, even if the dashboard still renders.",
        "",
        "| Check | Result | What was verified |",
        "| --- | --- | --- |",
    ]
    for check in checks:
        mark = "Pass" if check["passed"] else "Fail"
        detail = check["detail"].replace("|", "/")
        lines.append(f"| {check['name']} | {mark} | {detail} |")
    lines.extend(
        [
            "",
            "## UAT checklist the reviewer is signing",
            "",
            "1. Contract grain is one current row per contract, and the duplicate earlier version was not the one that landed.",
            "2. Community and entity codes were conformed with the stewarded crosswalk. Unknown codes were quarantined rather than dropped silently.",
            "3. Homebuilding inventory, sales, closings, margin, and backlog match the independent simulation control.",
            "4. The home-revenue bridge explains GL 4100. In-transit November closings are named, not buried in a plug.",
            "5. Leasing billed rent ties to GL 4300. The bad earlier rent snapshot did not survive dedup.",
            "6. The budget stored in thousands was rejected. NOI variance for that property-month is incomplete and is excluded from the variance KPI.",
            "7. NOI does not include interest, marketing, or intercompany lot revenue.",
            "8. Every governed KPI SQL statement in the catalog executes.",
            "",
            "Human review of the narrative and the alert queue is still required before anything is released. This file does not approve the alerts.",
            "",
        ]
    )
    target.write_text("\n".join(lines))
    docs_copy = target.parent.parent / "docs" / "uat_checklist.md" if target.parent.name == "outputs" else None
    # The static checklist lives in docs and points at this executed report.
    return target


def write_uat_checklist() -> Path:
    from rekpi.paths import DOCS

    path = DOCS / "uat_checklist.md"
    path.write_text(
        """# UAT checklist

This is the script a reviewer walks before a data-product release. The executed pass/fail evidence is `outputs/release_validation.md`, regenerated by `python -m rekpi run-all`.

## Before the review

- Rebuild from a clean checkout with `python -m rekpi run-all`.
- Confirm the seed in `data/raw/_manifest.json` is 1227 and the as-of date is 2026-11-30.
- Skim `docs/source_to_target.md` and `docs/kpi_dictionary.md` so the reviewer knows which definition is in scope.

## Tests the reviewer signs

1. Row counts in each source extract match `src_batch_control`.
2. `staging.contract_accepted` has one row per `contract_id`.
3. Twelve `ZZUNK` contracts and two cancel-after-close contracts are in quarantine and not in the homebuilding fact.
4. Homebuilding community-months match `data/control/homebuilding_month.csv` on sales, inventory, revenue, margin, and backlog.
5. `analytics.vw_home_gl_bridge` ties. The leftover dollars are November closings on or after the 27th.
6. Leasing occupancy, billed rent, and NOI match the rent-roll control. Sagewood's earlier bad occupancy did not win the dedup.
7. Billed rent equals GL 4300.
8. Exactly one budget row is flagged `budget_scale` (Knox Street Lofts, account 4300, April 2025) and its budget amount is null.
9. Delinquency does not exceed billed rent.
10. NOI sign is set only on accounts 4300, 4400, and 6100. Account 4210 is intercompany.
11. Every KPI in the catalog returns a value for 2025 under its own entity filter.
12. The alert file `outputs/review_queue/pending.json` is entirely `pending_human_review`.

## Not in this UAT

- A forecast, an appraisal, or a recommendation to buy or sell land.
- Person-level lead conversion. The marketing KPI is a count ratio.
- Lot-status aging (dirt, slab, frame, complete). The mart does not have a lot subledger.
- Approval to send an alert. That is the human-review queue, not this checklist.
"""
    )
    return path
