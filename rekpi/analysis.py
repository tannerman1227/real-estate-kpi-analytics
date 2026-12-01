"""Trends, budget variance, and anomaly flags, with the limits written next to the numbers."""

from __future__ import annotations

import statistics
from pathlib import Path

import duckdb
import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt
import pandas as pd

from rekpi.metrics import format_value, kpi_by_id, load_catalog, run_kpi
from rekpi.paths import ANALYSIS, IMAGES
from rekpi.reference import AS_OF

PALETTE = {
    "ink": "#1C2421",
    "green": "#1F4E3D",
    "gold": "#C4A35A",
    "clay": "#8C4A3A",
    "paper": "#F7F4EF",
    "muted": "#5E6A64",
}


def _kpi(con, catalog, kpi_id: str, start: str, end: str, **extra) -> dict:
    kpi = kpi_by_id(catalog, kpi_id)
    return run_kpi(
        con,
        kpi,
        entity_codes=list(extra.pop("entity_codes", kpi["entity_codes"])),
        start=start,
        end=end,
        community_code=extra.get("community_code"),
        metro=extra.get("metro"),
    )


def _flags_for_series(frame: pd.DataFrame, value_col: str, window: int = 12, z_cut: float = 2.5, min_hist: int = 8) -> list[dict]:
    flags = []
    values = frame[value_col].tolist()
    for index, value in enumerate(values):
        history = [item for item in values[max(0, index - window) : index] if pd.notna(item)]
        if len(history) < min_hist:
            continue
        mean = statistics.fmean(history)
        stdev = statistics.stdev(history) if len(history) > 1 else 0.0
        z_score = (value - mean) / stdev if stdev > 1e-9 else None
        quartiles = statistics.quantiles(history, n=4, method="inclusive")
        q1, q3 = quartiles[0], quartiles[2]
        iqr = q3 - q1
        low = q1 - 1.5 * iqr
        high = q3 + 1.5 * iqr
        z_flag = z_score is not None and abs(z_score) >= z_cut
        iqr_flag = value < low or value > high
        if not z_flag and not iqr_flag:
            continue
        reasons = []
        if z_flag:
            reasons.append(f"z-score {z_score:.2f} versus the prior {len(history)} periods")
        if iqr_flag:
            reasons.append(f"outside the 1.5 IQR fences [{low:.4f}, {high:.4f}]")
        flags.append(
            {
                "period_start": frame.iloc[index]["period_start"],
                "value": float(value),
                "history_mean": float(mean),
                "z_score": None if z_score is None else float(z_score),
                "z_flag": z_flag,
                "iqr_low": float(low),
                "iqr_high": float(high),
                "iqr_flag": iqr_flag,
                "method": " and ".join(reasons),
            }
        )
    return flags


def build_anomalies(con: duckdb.DuckDBPyConnection) -> pd.DataFrame:
    weekly = con.execute(
        """
        WITH weeks AS (
            SELECT full_date AS week_start
            FROM mart.dim_date
            WHERE day_of_month IS NOT NULL
              AND full_date = CAST(DATE_TRUNC('week', full_date) AS DATE)
              AND full_date BETWEEN DATE '2024-01-01' AND DATE '2026-11-23'
        ),
        communities AS (
            SELECT community_code, community_name, entity_code
            FROM mart.dim_community
            WHERE asset_class = 'Single Family'
        ),
        grid AS (
            SELECT * FROM communities CROSS JOIN weeks
        ),
        gross AS (
            SELECT community_code, CAST(DATE_TRUNC('week', contract_date) AS DATE) AS week_start, COUNT(*) AS n
            FROM staging.contract_accepted
            GROUP BY 1, 2
        ),
        cancels AS (
            SELECT community_code, CAST(DATE_TRUNC('week', cancel_date) AS DATE) AS week_start, COUNT(*) AS n
            FROM staging.contract_accepted
            WHERE cancel_date IS NOT NULL AND cancel_date <= DATE '2026-11-30'
            GROUP BY 1, 2
        )
        SELECT
            g.entity_code,
            g.community_code,
            g.community_name,
            g.week_start AS period_start,
            COALESCE(gr.n, 0) - COALESCE(ca.n, 0) AS metric_value
        FROM grid g
        LEFT JOIN gross gr ON gr.community_code = g.community_code AND gr.week_start = g.week_start
        LEFT JOIN cancels ca ON ca.community_code = g.community_code AND ca.week_start = g.week_start
        ORDER BY g.community_code, g.week_start
        """
    ).fetchdf()
    monthly = con.execute(
        """
        SELECT
            entity_code,
            community_code,
            community_name,
            month_start AS period_start,
            delinquent_balance * 1.0 / NULLIF(billed_rent, 0) AS metric_value
        FROM analytics.vw_leasing_monthly
        ORDER BY community_code, month_start
        """
    ).fetchdf()
    rows = []
    specs = [
        (weekly, "weekly_sales_pace", "HB", "Weekly net contracts versus this community's own prior 12 weeks."),
        (monthly, "delinquency_rate", "MC", "Monthly delinquency rate versus this property's own prior 12 months."),
    ]
    for frame, kpi_id, entity, note in specs:
        for (community_code, community_name), group in frame.groupby(["community_code", "community_name"], sort=True):
            group = group.sort_values("period_start")
            for flag in _flags_for_series(group, "metric_value"):
                rows.append(
                    {
                        "kpi_id": kpi_id,
                        "entity_code": entity,
                        "community_code": community_code,
                        "community_name": community_name,
                        "period_start": str(pd.Timestamp(flag["period_start"]).date()),
                        "value": flag["value"],
                        "history_mean": flag["history_mean"],
                        "z_score": flag["z_score"],
                        "z_flag": flag["z_flag"],
                        "iqr_low": flag["iqr_low"],
                        "iqr_high": flag["iqr_high"],
                        "iqr_flag": flag["iqr_flag"],
                        "method": flag["method"],
                        "note": note,
                    }
                )
    anomaly = pd.DataFrame(rows)
    if anomaly.empty:
        anomaly = pd.DataFrame(
            columns=[
                "kpi_id", "entity_code", "community_code", "community_name", "period_start",
                "value", "history_mean", "z_score", "z_flag", "iqr_low", "iqr_high", "iqr_flag", "method", "note",
            ]
        )
    anomaly.insert(0, "flag_id", [f"FLG-{index:04d}" for index in range(1, len(anomaly) + 1)])
    con.register("anomaly_frame", anomaly)
    con.execute("CREATE OR REPLACE TABLE mart.anomaly_flag AS SELECT * FROM anomaly_frame")
    con.unregister("anomaly_frame")
    con.execute("CREATE OR REPLACE VIEW analytics.vw_anomaly_flag AS SELECT * FROM mart.anomaly_flag")
    return anomaly


def _style_ax(ax, title: str, ylabel: str) -> None:
    ax.set_title(title, loc="left", color=PALETTE["ink"], fontsize=12, pad=10)
    ax.set_ylabel(ylabel, color=PALETTE["muted"])
    ax.tick_params(colors=PALETTE["muted"])
    ax.spines["top"].set_visible(False)
    ax.spines["right"].set_visible(False)
    ax.set_facecolor(PALETTE["paper"])
    ax.figure.set_facecolor(PALETTE["paper"])


def _save(fig, path: Path) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    fig.tight_layout()
    fig.savefig(path, dpi=140)
    plt.close(fig)


def write_charts(con: duckdb.DuckDBPyConnection, folder: Path) -> list[Path]:
    folder.mkdir(parents=True, exist_ok=True)
    paths = []
    sales = con.execute(
        """
        SELECT month_start, SUM(net_contracts) AS net_contracts, SUM(cancellations) * 1.0 / NULLIF(SUM(gross_contracts), 0) AS cancel_rate
        FROM analytics.vw_homebuilding_monthly
        GROUP BY 1 ORDER BY 1
        """
    ).fetchdf()
    fig, ax = plt.subplots(figsize=(9.2, 4.4))
    ax.plot(sales["month_start"], sales["net_contracts"], color=PALETTE["green"], linewidth=2)
    _style_ax(ax, "Homebuilding net contracts by month", "Net contracts")
    path = folder / "net_contracts.png"
    _save(fig, path)
    paths.append(path)

    fig, ax = plt.subplots(figsize=(9.2, 4.4))
    ax.plot(sales["month_start"], sales["cancel_rate"] * 100, color=PALETTE["clay"], linewidth=2)
    _style_ax(ax, "Cancellation rate by month (not a cohort)", "Percent")
    path = folder / "cancellation_rate.png"
    _save(fig, path)
    paths.append(path)

    noi = con.execute(
        """
        SELECT month_start,
               SUM(noi_actual) AS noi_actual,
               SUM(noi_budget) AS noi_budget
        FROM analytics.vw_leasing_monthly
        GROUP BY 1 ORDER BY 1
        """
    ).fetchdf()
    fig, ax = plt.subplots(figsize=(9.2, 4.4))
    ax.plot(noi["month_start"], noi["noi_actual"] / 1e6, color=PALETTE["green"], linewidth=2, label="Actual")
    ax.plot(noi["month_start"], noi["noi_budget"] / 1e6, color=PALETTE["gold"], linewidth=2, label="Budget")
    _style_ax(ax, "Living NOI versus budget", "NOI ($ millions)")
    ax.legend(frameon=False)
    path = folder / "noi_vs_budget.png"
    _save(fig, path)
    paths.append(path)

    knox = con.execute(
        """
        SELECT month_start,
               delinquent_balance * 1.0 / NULLIF(billed_rent, 0) AS knox,
               (
                   SELECT SUM(delinquent_balance) * 1.0 / NULLIF(SUM(billed_rent), 0)
                   FROM analytics.vw_leasing_monthly o
                   WHERE o.month_start = l.month_start AND o.community_code <> 'KNOXLF'
               ) AS others
        FROM analytics.vw_leasing_monthly l
        WHERE community_code = 'KNOXLF'
        ORDER BY 1
        """
    ).fetchdf()
    fig, ax = plt.subplots(figsize=(9.2, 4.4))
    ax.plot(knox["month_start"], knox["knox"] * 100, color=PALETTE["clay"], linewidth=2, label="Knox Street Lofts")
    ax.plot(knox["month_start"], knox["others"] * 100, color=PALETTE["green"], linewidth=2, label="Other Living properties")
    _style_ax(ax, "Delinquency rate", "Percent of billed rent")
    ax.legend(frameon=False)
    path = folder / "delinquency.png"
    _save(fig, path)
    paths.append(path)
    return paths


def _fmt_from(catalog, kpi_id: str, value) -> str:
    return format_value(kpi_by_id(catalog, kpi_id), value)


def build_headline(con: duckdb.DuckDBPyConnection) -> dict:
    catalog = load_catalog()
    periods = {
        "2024": ("2024-01-01", "2025-01-01"),
        "2025": ("2025-01-01", "2026-01-01"),
        "2026": ("2026-01-01", "2026-12-01"),
    }
    metrics = {}
    for year, (start, end) in periods.items():
        for kpi_id in (
            "sales_pace",
            "absorption_rate",
            "cancellation_rate",
            "gross_margin_per_closing",
            "cycle_time_days",
            "net_contracts",
            "closings",
            "occupancy_rate",
            "delinquency_rate",
            "noi_variance_pct",
            "lease_trade_out",
            "home_revenue_variance_pct",
        ):
            result = _kpi(con, catalog, kpi_id, start, end)
            metrics[f"{kpi_id}_{year}"] = {"value": result["value"], "display": _fmt_from(catalog, kpi_id, result["value"])}

    domain_h1 = _kpi(con, catalog, "lease_trade_out", "2026-01-01", "2026-07-01", community_code="DOMYRD")
    domain_h2 = _kpi(con, catalog, "lease_trade_out", "2026-07-01", "2026-12-01", community_code="DOMYRD")
    knox_aug = _kpi(con, catalog, "delinquency_rate", "2025-08-01", "2025-09-01", community_code="KNOXLF")
    knox_var = _kpi(con, catalog, "noi_variance_pct", "2025-08-01", "2025-09-01", community_code="KNOXLF")
    backlog = _kpi(con, catalog, "backlog_value", "2026-11-01", "2026-12-01")
    bridge = con.execute(
        "SELECT SUM(in_transit_revenue), SUM(event_revenue), SUM(gl_revenue) FROM analytics.vw_home_gl_bridge"
    ).fetchone()
    supply = con.execute(
        """
        SELECT year,
               SUM(lots_available_bom) * 1.0 / NULLIF(SUM(net_contracts), 0) AS months_supply,
               SUM(net_contracts) AS nets,
               SUM(lots_offered) AS offered
        FROM analytics.vw_homebuilding_monthly
        GROUP BY 1 ORDER BY 1
        """
    ).fetchdf()
    supply_map = {int(row.year): row for row in supply.itertuples(index=False)}
    phrases = [
        f"In 2025, homebuilding sales pace was {metrics['sales_pace_2025']['display']} net contracts per active community-month, down from {metrics['sales_pace_2024']['display']} in 2024.",
        f"2025 absorption was {metrics['absorption_rate_2025']['display']}, compared with {metrics['absorption_rate_2024']['display']} in 2024. Absorption is net contracts divided by lots offered (beginning inventory plus releases), not an annualized rate and not an average of community rates.",
        f"The 2025 cancellation rate was {metrics['cancellation_rate_2025']['display']}, compared with {metrics['cancellation_rate_2024']['display']} in 2024. Cancellations are dated in the cancel month, so this is not a cohort fallout rate.",
        f"Gross margin per closing was {metrics['gross_margin_per_closing_2025']['display']} in 2025 and {metrics['gross_margin_per_closing_2024']['display']} in 2024, on the operational close date, before overhead, marketing, and interest.",
        f"Average contract-to-close cycle time was {metrics['cycle_time_days_2025']['display']} days in 2025 and {metrics['cycle_time_days_2024']['display']} days in 2024.",
        f"Living occupancy in 2025 was {metrics['occupancy_rate_2025']['display']} and delinquency was {metrics['delinquency_rate_2025']['display']} of billed rent.",
        f"2025 NOI versus budget was {metrics['noi_variance_pct_2025']['display']} after dropping the one property-month whose budget failed the scale rule.",
        f"Knox Street Lofts delinquency was {format_value(kpi_by_id(catalog, 'delinquency_rate'), knox_aug['value'])} in August 2025, and NOI that month was {format_value(kpi_by_id(catalog, 'noi_variance_pct'), knox_var['value'])} versus budget.",
        f"Domain Yard lease trade-out was {format_value(kpi_by_id(catalog, 'lease_trade_out'), domain_h1['value'])} in the first half of 2026 and {format_value(kpi_by_id(catalog, 'lease_trade_out'), domain_h2['value'])} in the second half. The full-year 2026 rate was {metrics['lease_trade_out_2026']['display']}.",
        f"Home-closing revenue recognized in the GL is ${float(bridge[2]):,.0f}. Event-dated closing revenue is ${float(bridge[1]):,.0f}. The ${float(bridge[0]):,.0f} difference is November 2026 closings on or after the 27th, still in transit.",
        f"Backlog value at 30 November 2026 was {format_value(kpi_by_id(catalog, 'backlog_value'), backlog['value'])}.",
        "12 contracts with community code ZZUNK and 2 contracts with a cancel date after the close date were quarantined and are in neither the facts nor the GL.",
    ]
    return {
        "as_of": AS_OF.isoformat(),
        "metrics": metrics,
        "phrases": phrases,
        "months_supply_2024": None if supply_map[2024].months_supply is None else float(supply_map[2024].months_supply),
        "months_supply_2025": None if supply_map[2025].months_supply is None else float(supply_map[2025].months_supply),
        "domain_h1": format_value(kpi_by_id(catalog, "lease_trade_out"), domain_h1["value"]),
        "domain_h2": format_value(kpi_by_id(catalog, "lease_trade_out"), domain_h2["value"]),
        "in_transit_revenue": float(bridge[0]),
        "event_revenue": float(bridge[1]),
        "gl_revenue": float(bridge[2]),
    }


def write_report(con: duckdb.DuckDBPyConnection, headline: dict, anomalies: pd.DataFrame, path: Path | None = None) -> Path:
    catalog = load_catalog()
    target = path or (ANALYSIS / "analysis_report.md")
    target.parent.mkdir(parents=True, exist_ok=True)
    m = headline["metrics"]
    hill = con.execute(
        """
        SELECT MIN(month_start) AS first_zero
        FROM analytics.vw_homebuilding_monthly
        WHERE community_code = 'HILLCR' AND year = 2026 AND lots_offered = 0
        """
    ).fetchone()[0]
    misver = con.execute(
        """
        SELECT
            SUM(CASE WHEN month_start BETWEEN DATE '2025-03-01' AND DATE '2025-05-01' THEN cancellations END) * 1.0
                / NULLIF(SUM(CASE WHEN month_start BETWEEN DATE '2025-03-01' AND DATE '2025-05-01' THEN gross_contracts END), 0),
            SUM(CASE WHEN month_start < DATE '2025-03-01' OR month_start > DATE '2025-05-01' THEN cancellations END) * 1.0
                / NULLIF(SUM(CASE WHEN month_start < DATE '2025-03-01' OR month_start > DATE '2025-05-01' THEN gross_contracts END), 0)
        FROM analytics.vw_homebuilding_monthly
        WHERE community_code = 'MISVER' AND year = 2025
        """
    ).fetchone()
    clusters = _clusters(anomalies)
    lines = [
        "# What the numbers are doing",
        "",
        f"Synthetic operating history for Mesquite Range Partners, through {headline['as_of']}. Nothing here is a forecast or a recommendation.",
        "",
        "## How to read a rate in this package",
        "",
        "Every rate is recomputed from the summed numerator and the summed denominator. An 8-community average of community rates is not the division rate. Backlog is the last month in the window, not the sum of the months.",
        "",
        "## Homebuilding",
        "",
        headline["phrases"][0],
        "",
        headline["phrases"][1],
        "",
        (
            f"Using beginning inventory rather than lots offered, 2024 net sales covered the starting stock in about {headline['months_supply_2024']:.0f} months "
            f"and 2025 sales covered it in about {headline['months_supply_2025']:.0f} months. "
            "Those are sum of beginning-of-month lots divided by net contracts. They are not a prediction that the current lots will take that long to sell, because releases and cancellations keep moving the stock."
        ),
        "",
        headline["phrases"][2],
        "",
        (
            f"Mission Verde's March through May 2025 cancellation rate was {misver[0] * 100:.1f}%, "
            f"against {misver[1] * 100:.1f}% in the other months of 2025 at that community. "
            "That is a real cluster in this synthetic file. It does not say why buyers cancelled, and it does not restate the months the contracts were written."
        ),
        "",
        headline["phrases"][3],
        "",
        "The margin uses contract price after incentives, minus lot cost and build cost, on the close date. It will not match GL account 4100 minus account 5100 in a month with cutoff timing. It says nothing about overhead, land residual, or cash.",
        "",
        headline["phrases"][4],
        "",
        "Cycle time here is contract date to close date for homes that closed. Cancelled contracts are out. Homes still in backlog are out. It is not a construction-stage cycle.",
        "",
        (
            f"Hill Country Reserve offered no lots starting {hill}. "
            "A sold-out community drops out of the absorption denominator. If someone averages only the communities that still have lots, the division can look healthier because the sold-out community is missing. The governed rate keeps the community in the history and shows a zero denominator instead of dropping the row quietly."
        ),
        "",
        headline["phrases"][10],
        "",
        "Backlog value is contract price still open at that month end. It is not revenue and not a forecast of the price at closing.",
        "",
        "## Living, land, and the GL",
        "",
        headline["phrases"][5],
        "",
        headline["phrases"][6],
        "",
        "A small favorable NOI variance at entity level is not the same thing as every property making budget. "
        + headline["phrases"][7]
        + " The entity total nets that miss against properties that ran ahead of the smooth budget. April 2025 Knox Street rental budget was stored in thousands in the source file. The scale rule nulled it. That month is out of the variance KPI and still in actual NOI. The variance is therefore not a complete-year budget coverage statement until the reviewer reads the exception.",
        "",
        headline["phrases"][8],
        "",
        "Trade-out mixes new leases and renewals. The full-year number hides the first-half concession. It is not evidence that rents 'were flat all year,' and it is not a market index.",
        "",
        headline["phrases"][9],
        "",
        "That bridge is the whole difference between the operational close date and GL 4100 across the file. It is not a mystery plug. Quarantined contracts are in neither side.",
        "",
        "Intercompany lot-transfer revenue sits on the land entity in account 4210. Adding it to home closing revenue double counts the lot. Development cost variance against a smooth monthly budget will swing in delivery months even when the project is on its own annual plan. A quiet month is often just a month with no scheduled delivery.",
        "",
        "## Anomalies",
        "",
        (
            f"The screen flagged {len(anomalies)} community-period points. "
            "A point is flagged when it is at least 2.5 sample standard deviations from the prior 12 periods of the same series, or outside the 1.5 IQR fences of those periods. The current point is not part of its own history. Series shorter than 8 prior periods are not scored. "
            "With eight homebuilding communities and about 150 weeks, a 2.5-sigma screen will mark ordinary noise. Isolated flags are not a finding. Clusters are the ones worth a human look."
        ),
        "",
    ]
    if clusters:
        lines.append("Clusters (two or more flags for the same community and KPI within six periods):")
        lines.append("")
        for cluster in clusters[:12]:
            lines.append(
                f"- {cluster['community_name']} / {cluster['kpi_id']}: {cluster['count']} flags from {cluster['start']} to {cluster['end']}."
            )
        lines.append("")
    lines.extend(
        [
            "A flag does not identify a broken process, a bad actor, or next month's value. Weekly net contracts are small integers, so the fences are jumpy. Delinquency flags on Knox Street from late 2025 line up with the occupancy drop already visible in the rent roll; the flag is a pointer back to that roll, not a second independent fact.",
            "",
            "## What this does not mean",
            "",
            "- It does not say the 2025 slowdown was caused by rates, price, or product. The generator has those patterns baked in. The warehouse can show where the math moved, not the cause.",
            "- It does not produce a lot-status aging. There is no dirt-versus-complete subledger.",
            "- It does not convert leads at the person level. Lead-to-contract is two independent counts.",
            "- It does not consolidate the three entities into equity value. Intercompany lots are flagged so they can be left out.",
            "- It does not release an alert. Flags and the monthly summary sit in the review queue until a person accepts them.",
            "",
        ]
    )
    target.write_text("\n".join(lines))
    return target


def _clusters(anomalies: pd.DataFrame) -> list[dict]:
    if anomalies.empty:
        return []
    found = []
    work = anomalies.copy()
    work["period_start"] = pd.to_datetime(work["period_start"])
    for (community, kpi_id), group in work.groupby(["community_code", "kpi_id"]):
        group = group.sort_values("period_start")
        dates = group["period_start"].tolist()
        run = [dates[0]]
        for current, previous in zip(dates[1:], dates):
            if (current - previous).days <= 45:
                run.append(current)
            else:
                if len(run) >= 2:
                    found.append(_cluster_row(group, run, kpi_id))
                run = [current]
        if len(run) >= 2:
            found.append(_cluster_row(group, run, kpi_id))
    found.sort(key=lambda item: item["count"], reverse=True)
    return found


def _cluster_row(group: pd.DataFrame, run: list, kpi_id: str) -> dict:
    return {
        "community_name": group["community_name"].iloc[0],
        "kpi_id": kpi_id,
        "count": len(run),
        "start": run[0].date().isoformat(),
        "end": run[-1].date().isoformat(),
    }


def run_analysis(con: duckdb.DuckDBPyConnection) -> dict:
    anomalies = build_anomalies(con)
    charts = write_charts(con, ANALYSIS)
    for chart in charts:
        IMAGES.mkdir(parents=True, exist_ok=True)
        target = IMAGES / chart.name
        target.write_bytes(chart.read_bytes())
    headline = build_headline(con)
    write_report(con, headline, anomalies)
    anomalies.to_csv(ANALYSIS / "anomaly_flags.csv", index=False)
    return {"headline": headline, "anomaly_rows": int(len(anomalies)), "charts": [str(path) for path in charts]}
