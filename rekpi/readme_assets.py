"""Charts and figure values for the README.

`python -m rekpi run-all` calls this after the warehouse, the checks, and the
anomaly flags exist. The PNGs land in docs/images/readme. The JSON next to
the other outputs is the source for the numbers printed in the README.
"""

from __future__ import annotations

import json

import duckdb
import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt
import pandas as pd
from matplotlib.patches import FancyBboxPatch

from rekpi.metrics import format_value, kpi_by_id, load_catalog, run_kpi
from rekpi.paths import IMAGES, OUTPUTS

README_IMAGES = IMAGES / "readme"
INK = "#1C2421"
GREEN = "#1F4E3D"
GOLD = "#C4A35A"
CLAY = "#8C4A3A"
PAPER = "#F7F4EF"
MUTED = "#5E6A64"
YEAR_COLORS = {2024: GREEN, 2025: GOLD, 2026: CLAY}


def _style(ax, title: str, xlabel: str = "", ylabel: str = "") -> None:
    ax.set_title(title, loc="left", color=INK, fontsize=13, pad=12)
    if xlabel:
        ax.set_xlabel(xlabel, color=MUTED)
    if ylabel:
        ax.set_ylabel(ylabel, color=MUTED)
    ax.tick_params(colors=MUTED)
    ax.spines["top"].set_visible(False)
    ax.spines["right"].set_visible(False)
    ax.set_facecolor(PAPER)
    ax.figure.set_facecolor(PAPER)


def _save(fig, name: str) -> str:
    README_IMAGES.mkdir(parents=True, exist_ok=True)
    path = README_IMAGES / name
    fig.tight_layout(rect=(0, 0.06, 1, 1))
    fig.savefig(path, dpi=140)
    plt.close(fig)
    return f"docs/images/readme/{name}"


def _year_value(con, catalog, kpi_id: str, year: int) -> str:
    kpi = kpi_by_id(catalog, kpi_id)
    result = run_kpi(
        con,
        kpi,
        entity_codes=list(kpi["entity_codes"]),
        start=f"{year}-01-01",
        end=f"{year + 1}-01-01",
    )
    return format_value(kpi, result["value"])


def render_readme_assets(con: duckdb.DuckDBPyConnection, checks: list[dict]) -> dict:
    catalog = load_catalog()
    paths = [
        _sales_pace(con),
        _cancellation_trend(con),
        _noi_variance(con),
        _occupancy_trend(con),
        _anomaly_chart(con),
        _quality_chart(checks),
        _gl_bridge(con),
    ]
    table = []
    for kpi_id, label in (
        ("sales_pace", "Sales pace (net contracts per community-month)"),
        ("absorption_rate", "Absorption"),
        ("cancellation_rate", "Cancellation rate"),
        ("gross_margin_per_closing", "Gross margin per closing"),
        ("occupancy_rate", "Occupancy"),
        ("noi_variance_pct", "NOI vs budget"),
    ):
        table.append(
            {
                "kpi": label,
                "y2024": _year_value(con, catalog, kpi_id, 2024),
                "y2025": _year_value(con, catalog, kpi_id, 2025),
            }
        )
    bridge = con.execute(
        """
        SELECT
            SUM(event_revenue) AS event_revenue,
            SUM(gl_revenue) AS gl_revenue,
            SUM(in_transit_revenue) AS in_transit
        FROM analytics.vw_home_gl_bridge
        """
    ).fetchone()
    figures = {
        "charts": paths,
        "table": table,
        "in_transit_display": f"${float(bridge[2]):,.0f}",
        "event_revenue_display": f"${float(bridge[0]):,.0f}",
        "gl_revenue_display": f"${float(bridge[1]):,.0f}",
        "checks_passed": sum(1 for check in checks if check["passed"]),
        "checks_total": len(checks),
    }
    OUTPUTS.mkdir(parents=True, exist_ok=True)
    (OUTPUTS / "readme_figures.json").write_text(json.dumps(figures, indent=2) + "\n")
    return figures


def _sales_pace(con: duckdb.DuckDBPyConnection) -> str:
    frame = con.execute(
        """
        SELECT community_name, year,
               SUM(net_contracts) * 1.0 / NULLIF(SUM(is_active_selling), 0) AS pace
        FROM analytics.vw_homebuilding_monthly
        WHERE year IN (2024, 2025, 2026)
        GROUP BY 1, 2
        ORDER BY community_name, year
        """
    ).fetchdf()
    order = (
        frame[frame["year"] == 2025]
        .sort_values("pace", ascending=True)["community_name"]
        .tolist()
    )
    fig, ax = plt.subplots(figsize=(10.2, 5.6))
    import numpy as np

    y = np.arange(len(order))
    height = 0.24
    for offset, year in ((-height, 2024), (0, 2025), (height, 2026)):
        values = [
            float(frame[(frame["community_name"] == name) & (frame["year"] == year)]["pace"].iloc[0])
            for name in order
        ]
        ax.barh(y + offset, values, height=height, color=YEAR_COLORS[year], label=str(year))
    ax.set_yticks(y)
    ax.set_yticklabels(order)
    _style(ax, "Sales pace by community", xlabel="Net contracts per active community-month")
    ax.legend(frameon=False, ncol=3, loc="lower right", bbox_to_anchor=(1, 1.14))
    fig.text(0.01, 0.01, "2026 runs through November. Pace is net contracts divided by active community-months, not an average of monthly rates.", color=MUTED, fontsize=8)
    return _save(fig, "sales_pace_by_community.png")


def _cancellation_trend(con: duckdb.DuckDBPyConnection) -> str:
    frame = con.execute(
        """
        SELECT month_start,
               SUM(cancellations) * 1.0 / NULLIF(SUM(gross_contracts), 0) AS cancel_rate
        FROM analytics.vw_homebuilding_monthly
        GROUP BY 1
        ORDER BY 1
        """
    ).fetchdf()
    fig, ax = plt.subplots(figsize=(10.2, 4.6))
    ax.plot(frame["month_start"], frame["cancel_rate"] * 100, color=CLAY, linewidth=2)
    ax.fill_between(frame["month_start"], frame["cancel_rate"] * 100, color=CLAY, alpha=0.12)
    _style(ax, "Homebuilding cancellation rate by month", ylabel="Percent of gross contracts")
    fig.text(0.01, 0.01, "A cancellation counts in the month it is dated, which may not be the month the contract was written.", color=MUTED, fontsize=8)
    return _save(fig, "cancellation_trend.png")


def _noi_variance(con: duckdb.DuckDBPyConnection) -> str:
    frame = con.execute(
        """
        SELECT community_name,
               (
                   SUM(CASE WHEN noi_budget IS NOT NULL THEN noi_actual END) - SUM(noi_budget)
               ) / NULLIF(SUM(noi_budget), 0) AS variance
        FROM analytics.vw_leasing_monthly
        WHERE year = 2025 AND noi_budget IS NOT NULL
        GROUP BY 1
        ORDER BY variance
        """
    ).fetchdf()
    fig, ax = plt.subplots(figsize=(10.2, 4.8))
    colors = [CLAY if value < 0 else GREEN for value in frame["variance"]]
    ax.barh(frame["community_name"], frame["variance"] * 100, color=colors)
    ax.axvline(0, color=INK, linewidth=0.8)
    _style(ax, "2025 NOI versus budget, by property", xlabel="Percent. Negative means under budget.")
    fig.text(0.01, 0.01, "April 2025 Knox Street budget was rejected by the scale rule and is not in this variance.", color=MUTED, fontsize=8)
    return _save(fig, "noi_variance.png")


def _occupancy_trend(con: duckdb.DuckDBPyConnection) -> str:
    frame = con.execute(
        """
        SELECT month_start,
               SUM(units_occupied) * 1.0 / NULLIF(SUM(units_total), 0) AS occupancy
        FROM analytics.vw_leasing_monthly
        GROUP BY 1
        ORDER BY 1
        """
    ).fetchdf()
    fig, ax = plt.subplots(figsize=(10.2, 4.6))
    ax.plot(frame["month_start"], frame["occupancy"] * 100, color=GREEN, linewidth=2)
    ax.set_ylim(80, 100)
    _style(ax, "Living occupancy by month", ylabel="Occupied units / total units, percent")
    fig.text(0.01, 0.01, "A larger property counts more than a smaller one. This is unit occupancy, not a rent-collected rate.", color=MUTED, fontsize=8)
    return _save(fig, "occupancy_trend.png")


def _anomaly_chart(con: duckdb.DuckDBPyConnection) -> str:
    series = con.execute(
        """
        SELECT month_start,
               delinquent_balance * 1.0 / NULLIF(billed_rent, 0) AS rate
        FROM analytics.vw_leasing_monthly
        WHERE community_code = 'KNOXLF'
        ORDER BY 1
        """
    ).fetchdf()
    flags = con.execute(
        """
        SELECT CAST(period_start AS DATE) AS month_start, value
        FROM analytics.vw_anomaly_flag
        WHERE community_code = 'KNOXLF' AND kpi_id = 'delinquency_rate'
        """
    ).fetchdf()
    fig, ax = plt.subplots(figsize=(10.2, 4.8))
    ax.plot(series["month_start"], series["rate"] * 100, color=GREEN, linewidth=2, label="Knox Street delinquency")
    if not flags.empty:
        flags["month_start"] = pd.to_datetime(flags["month_start"])
        ax.scatter(flags["month_start"], flags["value"] * 100, color=CLAY, s=46, zorder=3, label="Flagged vs its own history")
    _style(ax, "Delinquency at Knox Street Lofts, with anomaly flags", ylabel="Percent of billed rent")
    ax.legend(frameon=False, loc="upper left")
    fig.text(0.01, 0.01, "A flag is unusual versus the prior 12 months at this property. It is not, by itself, a cause.", color=MUTED, fontsize=8)
    return _save(fig, "anomaly_flags.png")


def _quality_chart(checks: list[dict]) -> str:
    fig, ax = plt.subplots(figsize=(10.2, 6.2))
    ax.set_xlim(0, 1)
    ax.set_ylim(0, 1)
    ax.axis("off")
    fig.patch.set_facecolor(PAPER)
    passed = sum(1 for check in checks if check["passed"])
    ax.set_title(f"Data-quality checks: {passed} of {len(checks)} passed", loc="left", color=INK, fontsize=13, pad=8)
    rows = list(reversed(checks))
    for index, check in enumerate(rows):
        y = 0.04 + index * (0.88 / max(len(rows), 1))
        ax.add_patch(FancyBboxPatch((0.02, y), 0.96, 0.055, boxstyle="round,pad=0.004,rounding_size=0.008", linewidth=0, facecolor="white"))
        mark = "Pass" if check["passed"] else "Fail"
        color = GREEN if check["passed"] else CLAY
        ax.text(0.04, y + 0.02, check["name"], color=INK, fontsize=8, va="center")
        ax.text(0.94, y + 0.02, mark, color=color, fontsize=8, va="center", ha="right", fontweight="bold")
    return _save(fig, "quality_checks.png")


def _gl_bridge(con: duckdb.DuckDBPyConnection) -> str:
    frame = con.execute(
        """
        SELECT month_start,
               event_revenue - gl_revenue AS gap,
               in_transit_revenue
        FROM analytics.vw_home_gl_bridge
        ORDER BY 1
        """
    ).fetchdf()
    transit = float(frame["in_transit_revenue"].sum())
    fig, ax = plt.subplots(figsize=(10.2, 4.8))
    # The last month is the only one with dollars still in transit. Earlier
    # bars are timing: closings after the cutoff move into the next month.
    colors = [CLAY if index == len(frame) - 1 else GREEN for index in range(len(frame))]
    ax.bar(frame["month_start"], frame["gap"] / 1_000_000, color=colors, width=20)
    ax.axhline(0, color=INK, linewidth=0.6)
    _style(ax, "Monthly gap: close-date revenue minus GL 4100", ylabel="Dollars, millions")
    fig.text(
        0.01,
        0.01,
        f"Most bars are closings the cutoff moved into the next month. Added together they equal ${transit:,.0f}, which is still in transit.",
        color=MUTED,
        fontsize=8,
    )
    return _save(fig, "gl_bridge.png")
