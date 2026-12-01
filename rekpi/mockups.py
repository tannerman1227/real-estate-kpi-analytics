"""Report-page mockups.

Power BI Desktop is not available in this Linux environment, so these images
are drawn in Python from the same governed KPI results the PBIR report binds
to. They are mockups of the report, not screenshots of Desktop.
"""

from __future__ import annotations

from pathlib import Path

import duckdb
import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt
from matplotlib.patches import FancyBboxPatch

from rekpi.metrics import format_value, kpi_by_id, load_catalog, run_kpi
from rekpi.paths import IMAGES

INK = "#1C2421"
GREEN = "#1F4E3D"
CLAY = "#8C4A3A"
PAPER = "#F7F4EF"
CARD = "#FFFCF7"


def _card(ax, x, y, w, h, label, value):
    patch = FancyBboxPatch(
        (x, y), w, h, boxstyle="round,pad=0.008,rounding_size=0.02",
        linewidth=0, facecolor=CARD, mutation_aspect=0.6,
    )
    ax.add_patch(patch)
    ax.text(x + 0.02, y + h - 0.035, label, color="#5E6A64", fontsize=9, ha="left", va="top")
    ax.text(x + 0.02, y + 0.03, value, color=GREEN, fontsize=16, fontweight="bold", ha="left", va="bottom")


def _canvas(title: str, subtitle: str):
    fig, ax = plt.subplots(figsize=(12.8, 7.2))
    ax.set_xlim(0, 1)
    ax.set_ylim(0, 1)
    ax.axis("off")
    fig.patch.set_facecolor(PAPER)
    ax.set_facecolor(PAPER)
    ax.add_patch(plt.Rectangle((0, 0.90), 1, 0.10, color=GREEN, transform=ax.transAxes, zorder=0))
    ax.text(0.03, 0.955, title, color="white", fontsize=16, fontweight="bold", va="center")
    ax.text(0.03, 0.915, subtitle, color="#E4D7C3", fontsize=8, va="center")
    return fig, ax


def render_mockups(con: duckdb.DuckDBPyConnection, folder: Path | None = None) -> list[Path]:
    folder = folder or IMAGES
    folder.mkdir(parents=True, exist_ok=True)
    catalog = load_catalog()
    cards = []
    for kpi_id, label in (
        ("absorption_rate", "Absorption 2025"),
        ("sales_pace", "Sales pace 2025"),
        ("cancellation_rate", "Cancellation rate 2025"),
        ("gross_margin_per_closing", "Margin per closing 2025"),
        ("occupancy_rate", "Occupancy 2025"),
        ("noi_variance_pct", "NOI vs budget 2025"),
    ):
        kpi = kpi_by_id(catalog, kpi_id)
        result = run_kpi(con, kpi, entity_codes=list(kpi["entity_codes"]), start="2025-01-01", end="2026-01-01")
        cards.append((label, format_value(kpi, result["value"])))

    fig, ax = _canvas(
        "Mesquite Range  ·  Executive KPI",
        "Mockup of the PBIR executive page. Numbers are the governed 2025 KPIs. Not a Power BI Desktop screenshot.",
    )
    positions = [(0.03, 0.70), (0.35, 0.70), (0.67, 0.70), (0.03, 0.50), (0.35, 0.50), (0.67, 0.50)]
    for (label, value), (x, y) in zip(cards, positions):
        _card(ax, x, y, 0.28, 0.16, label, value)
    ax.text(
        0.03,
        0.40,
        "The report slicers filter DimDate and DimEntity. Measures are the DAX in powerbi/measures/kpi_measures.dax.",
        color=INK,
        fontsize=9,
    )
    ax.text(
        0.03,
        0.34,
        "Absorption and pace are ratios of sums. Backlog, on the variance page logic, is the last month in the filter.",
        color=INK,
        fontsize=9,
    )
    executive = folder / "powerbi_executive_mockup.png"
    fig.savefig(executive, dpi=140)
    plt.close(fig)

    variance = con.execute(
        """
        SELECT community_name,
               (SUM(noi_actual) - SUM(noi_budget)) / NULLIF(SUM(noi_budget), 0) AS variance
        FROM analytics.vw_leasing_monthly
        WHERE year = 2025 AND noi_budget IS NOT NULL
        GROUP BY 1
        ORDER BY variance
        """
    ).fetchdf()
    fig, ax = plt.subplots(figsize=(12.8, 7.2))
    fig.patch.set_facecolor(PAPER)
    ax.set_facecolor(PAPER)
    colors = [CLAY if value < 0 else GREEN for value in variance["variance"]]
    ax.barh(variance["community_name"], variance["variance"] * 100, color=colors)
    ax.set_xlabel("2025 NOI versus budget (%)")
    ax.set_title("Mesquite Range  ·  Variance and drilldown", loc="left", color=GREEN, fontsize=16, pad=12)
    ax.tick_params(colors=INK)
    ax.spines["top"].set_visible(False)
    ax.spines["right"].set_visible(False)
    fig.text(
        0.01,
        0.01,
        "Mockup of the PBIR variance page, drawn from analytics.vw_leasing_monthly. Not a Power BI Desktop screenshot.",
        color="#5E6A64",
        fontsize=8,
    )
    fig.tight_layout(rect=(0, 0.04, 1, 1))
    variance_path = folder / "powerbi_variance_mockup.png"
    fig.savefig(variance_path, dpi=140)
    plt.close(fig)
    return [executive, variance_path]
