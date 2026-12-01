"""Power BI project (PBIP) with a TMDL semantic model and a PBIR report.

Power BI Desktop is not run in this environment. The project is the real
model and report definition. Opening it requires Desktop current enough for
PBIR and TMDL, and the DataRoot parameter pointed at powerbi/data.
"""

from __future__ import annotations

import json
from pathlib import Path

import duckdb
import pandas as pd

from rekpi.paths import POWERBI, POWERBI_DATA
from rekpi.reference import COMPANY

PBIP = POWERBI / "MesquiteRangeKPI.pbip"
MODEL = POWERBI / "MesquiteRangeKPI.SemanticModel"
REPORT = POWERBI / "MesquiteRangeKPI.Report"

# Measures the DAX file, the TMDL model, and the reconciliation test share.
MEASURES = [
    {
        "name": "Net Contracts",
        "table": "FactHomebuildingMonth",
        "kpi_id": "net_contracts",
        "folder": "Homebuilding",
        "format": "#,##0",
        "dax": "SUM(FactHomebuildingMonth[net_contracts])",
        "eval": ("sum", "FactHomebuildingMonth", "net_contracts"),
    },
    {
        "name": "Sales Pace",
        "table": "FactHomebuildingMonth",
        "kpi_id": "sales_pace",
        "folder": "Homebuilding",
        "format": "0.00",
        "dax": "DIVIDE(SUM(FactHomebuildingMonth[net_contracts]), SUM(FactHomebuildingMonth[is_active_selling]))",
        "eval": ("ratio", "FactHomebuildingMonth", "net_contracts", "is_active_selling"),
    },
    {
        "name": "Absorption Rate",
        "table": "FactHomebuildingMonth",
        "kpi_id": "absorption_rate",
        "folder": "Homebuilding",
        "format": "0.0%",
        "dax": "DIVIDE(SUM(FactHomebuildingMonth[net_contracts]), SUM(FactHomebuildingMonth[lots_offered]))",
        "eval": ("ratio", "FactHomebuildingMonth", "net_contracts", "lots_offered"),
    },
    {
        "name": "Cancellation Rate",
        "table": "FactHomebuildingMonth",
        "kpi_id": "cancellation_rate",
        "folder": "Homebuilding",
        "format": "0.0%",
        "dax": "DIVIDE(SUM(FactHomebuildingMonth[cancellations]), SUM(FactHomebuildingMonth[gross_contracts]))",
        "eval": ("ratio", "FactHomebuildingMonth", "cancellations", "gross_contracts"),
    },
    {
        "name": "Gross Margin per Closing",
        "table": "FactHomebuildingMonth",
        "kpi_id": "gross_margin_per_closing",
        "folder": "Homebuilding",
        "format": "$#,##0",
        "dax": "DIVIDE(SUM(FactHomebuildingMonth[gross_margin_amount]), SUM(FactHomebuildingMonth[closings]))",
        "eval": ("ratio", "FactHomebuildingMonth", "gross_margin_amount", "closings"),
    },
    {
        "name": "Gross Margin Percent",
        "table": "FactHomebuildingMonth",
        "kpi_id": "gross_margin_pct",
        "folder": "Homebuilding",
        "format": "0.0%",
        "dax": "DIVIDE(SUM(FactHomebuildingMonth[gross_margin_amount]), SUM(FactHomebuildingMonth[closing_revenue]))",
        "eval": ("ratio", "FactHomebuildingMonth", "gross_margin_amount", "closing_revenue"),
    },
    {
        "name": "Cycle Time Days",
        "table": "FactHomebuildingMonth",
        "kpi_id": "cycle_time_days",
        "folder": "Homebuilding",
        "format": "0.0",
        "dax": "DIVIDE(SUM(FactHomebuildingMonth[cycle_time_days_sum]), SUM(FactHomebuildingMonth[closings]))",
        "eval": ("ratio", "FactHomebuildingMonth", "cycle_time_days_sum", "closings"),
    },
    {
        "name": "Backlog Value",
        "table": "FactHomebuildingMonth",
        "kpi_id": "backlog_value",
        "folder": "Homebuilding",
        "format": "$#,##0",
        "dax": (
            "VAR LastMonth = MAX(FactHomebuildingMonth[month_start])\n"
            "RETURN\n"
            "    CALCULATE(\n"
            "        SUM(FactHomebuildingMonth[backlog_value_eom]),\n"
            "        FactHomebuildingMonth[month_start] = LastMonth\n"
            "    )"
        ),
        "eval": ("eop", "FactHomebuildingMonth", "backlog_value_eom"),
    },
    {
        "name": "Occupancy Rate",
        "table": "FactLeasingMonth",
        "kpi_id": "occupancy_rate",
        "folder": "Living",
        "format": "0.0%",
        "dax": "DIVIDE(SUM(FactLeasingMonth[units_occupied]), SUM(FactLeasingMonth[units_total]))",
        "eval": ("ratio", "FactLeasingMonth", "units_occupied", "units_total"),
    },
    {
        "name": "Lease Trade-out",
        "table": "FactLeasingMonth",
        "kpi_id": "lease_trade_out",
        "folder": "Living",
        "format": "0.0%",
        "dax": "DIVIDE(SUM(FactLeasingMonth[tradeout_delta]), SUM(FactLeasingMonth[tradeout_prior_rent]))",
        "eval": ("ratio", "FactLeasingMonth", "tradeout_delta", "tradeout_prior_rent"),
    },
    {
        "name": "Delinquency Rate",
        "table": "FactLeasingMonth",
        "kpi_id": "delinquency_rate",
        "folder": "Living",
        "format": "0.0%",
        "dax": "DIVIDE(SUM(FactLeasingMonth[delinquent_balance]), SUM(FactLeasingMonth[billed_rent]))",
        "eval": ("ratio", "FactLeasingMonth", "delinquent_balance", "billed_rent"),
    },
    {
        "name": "NOI Actual",
        "table": "FactLeasingMonth",
        "kpi_id": "noi",
        "folder": "Living",
        "format": "$#,##0",
        "dax": "SUM(FactLeasingMonth[noi_actual])",
        "eval": ("sum", "FactLeasingMonth", "noi_actual"),
    },
    {
        "name": "NOI vs Budget",
        "table": "FactLeasingMonth",
        "kpi_id": "noi_variance_pct",
        "folder": "Living",
        "format": "0.0%",
        "dax": (
            "DIVIDE(\n"
            "    SUM(FactLeasingMonth[noi_actual_in_budget]) - SUM(FactLeasingMonth[noi_budget]),\n"
            "    SUM(FactLeasingMonth[noi_budget])\n"
            ")"
        ),
        "eval": ("variance", "FactLeasingMonth", "noi_actual_in_budget", "noi_budget"),
    },
    {
        "name": "Home Revenue vs Budget",
        "table": "FactGlMonth",
        "kpi_id": "home_revenue_variance_pct",
        "folder": "Finance",
        "format": "0.0%",
        "dax": (
            "DIVIDE(\n"
            "    CALCULATE(SUM(FactGlMonth[amount_actual]), DimAccount[account_code] = \"4100\")\n"
            "        - CALCULATE(SUM(FactGlMonth[amount_budget]), DimAccount[account_code] = \"4100\"),\n"
            "    CALCULATE(SUM(FactGlMonth[amount_budget]), DimAccount[account_code] = \"4100\")\n"
            ")"
        ),
        "eval": ("gl_variance", "4100"),
    },
    {
        "name": "NOI Actual GL",
        "table": "FactGlMonth",
        "kpi_id": "noi",
        "folder": "Finance",
        "format": "$#,##0",
        "dax": (
            "SUMX(\n"
            "    FILTER(DimAccount, DimAccount[sign_for_noi] <> 0),\n"
            "    CALCULATE(SUM(FactGlMonth[amount_actual])) * DimAccount[sign_for_noi]\n"
            ")"
        ),
        "eval": ("gl_noi",),
    },
    {
        "name": "Lots Delivered",
        "table": "FactLandMonth",
        "kpi_id": "lots_delivered",
        "folder": "Land",
        "format": "#,##0",
        "dax": "SUM(FactLandMonth[lots_delivered])",
        "eval": ("sum", "FactLandMonth", "lots_delivered"),
    },
    {
        "name": "Intercompany Lot Revenue",
        "table": "FactLandMonth",
        "kpi_id": "intercompany_lot_revenue",
        "folder": "Land",
        "format": "$#,##0",
        "dax": "SUM(FactLandMonth[intercompany_revenue])",
        "eval": ("sum", "FactLandMonth", "intercompany_revenue"),
    },
]


def _write_csv(frame: pd.DataFrame, path: Path) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    out = frame.copy()
    for column in out.columns:
        if pd.api.types.is_datetime64_any_dtype(out[column]):
            out[column] = out[column].dt.strftime("%Y-%m-%d")
    out.to_csv(path, index=False, lineterminator="\n")


def export_frames(con: duckdb.DuckDBPyConnection) -> dict[str, pd.DataFrame]:
    frames = {
        "DimDate": con.execute(
            """
            SELECT date_key, full_date, year, quarter, month_num, month_name, year_month, day_of_month
            FROM mart.dim_date
            ORDER BY date_key
            """
        ).fetchdf(),
        "DimEntity": con.execute(
            "SELECT entity_key, entity_code, entity_name, division FROM mart.dim_entity ORDER BY entity_key"
        ).fetchdf(),
        "DimCommunity": con.execute(
            """
            SELECT community_key, entity_key, community_code, community_name, metro, city, asset_class
            FROM mart.dim_community ORDER BY community_key
            """
        ).fetchdf(),
        "DimAccount": con.execute(
            """
            SELECT account_key, account_code, account_name, statement_line, sign_for_noi, consolidation, kpi_group
            FROM mart.dim_account ORDER BY account_key
            """
        ).fetchdf(),
        "DimChannel": con.execute(
            "SELECT channel_key, channel_name FROM mart.dim_channel ORDER BY channel_key"
        ).fetchdf(),
        "FactHomebuildingMonth": con.execute(
            """
            SELECT
                f.date_key, f.entity_key, f.community_key, e.entity_code, c.community_code,
                f.month_start, f.lots_available_bom, f.lots_released, f.lots_offered,
                f.gross_contracts, f.cancellations, f.net_contracts, f.closings, f.starts,
                f.closing_revenue, f.closing_cost, f.gross_margin_amount, f.cycle_time_days_sum,
                f.backlog_homes_eom, f.backlog_value_eom, f.is_active_selling,
                COALESCE(l.leads, 0) AS leads, COALESCE(l.traffic, 0) AS traffic
            FROM mart.fact_homebuilding_month f
            JOIN mart.dim_entity e ON e.entity_key = f.entity_key
            JOIN mart.dim_community c ON c.community_key = f.community_key
            LEFT JOIN mart.fact_lead_month l
              ON l.community_key = f.community_key AND l.month_start = f.month_start
            ORDER BY f.month_start, c.community_code
            """
        ).fetchdf(),
        "FactLeasingMonth": con.execute(
            """
            SELECT
                f.date_key, f.entity_key, f.community_key, e.entity_code, c.community_code, f.month_start,
                f.units_total, f.units_occupied, f.billed_rent, f.other_income, f.operating_expense,
                f.noi_actual, f.noi_budget,
                CASE WHEN f.noi_budget IS NULL THEN NULL ELSE f.noi_actual END AS noi_actual_in_budget,
                f.delinquent_balance, f.tradeout_prior_rent, f.tradeout_delta, f.tradeout_events
            FROM mart.fact_leasing_month f
            JOIN mart.dim_entity e ON e.entity_key = f.entity_key
            JOIN mart.dim_community c ON c.community_key = f.community_key
            ORDER BY f.month_start, c.community_code
            """
        ).fetchdf(),
        "FactLandMonth": con.execute(
            """
            SELECT
                f.date_key, f.entity_key, f.community_key, e.entity_code, c.community_code, f.month_start,
                f.lots_delivered, f.development_cost, f.development_cost_budget, f.intercompany_revenue
            FROM mart.fact_land_month f
            JOIN mart.dim_entity e ON e.entity_key = f.entity_key
            JOIN mart.dim_community c ON c.community_key = f.community_key
            ORDER BY f.month_start, c.community_code
            """
        ).fetchdf(),
        "FactGlMonth": con.execute(
            """
            SELECT
                f.date_key, f.entity_key, f.community_key, f.account_key,
                e.entity_code, c.community_code, a.account_code, a.sign_for_noi,
                f.month_start, f.amount_actual, f.amount_budget
            FROM mart.fact_gl_month f
            JOIN mart.dim_entity e ON e.entity_key = f.entity_key
            JOIN mart.dim_community c ON c.community_key = f.community_key
            JOIN mart.dim_account a ON a.account_key = f.account_key
            ORDER BY f.month_start, c.community_code, a.account_code
            """
        ).fetchdf(),
        "FactLeadWeek": con.execute(
            """
            SELECT f.date_key, f.entity_key, f.community_key, f.channel_key, e.entity_code,
                   f.week_start, f.leads, f.traffic
            FROM mart.fact_lead_week f
            JOIN mart.dim_entity e ON e.entity_key = f.entity_key
            ORDER BY f.week_start, f.community_key, f.channel_key
            """
        ).fetchdf(),
    }
    for name, frame in frames.items():
        _write_csv(frame, POWERBI_DATA / f"{name}.csv")
    return frames


def evaluate_measure(spec: dict, frames: dict[str, pd.DataFrame], year: int, entity: str):
    kind = spec["eval"][0]
    if kind in {"sum", "ratio", "variance", "eop"}:
        table = spec["eval"][1]
        frame = frames[table].copy()
        frame["month_start"] = pd.to_datetime(frame["month_start"])
        frame = frame[(frame["entity_code"] == entity) & (frame["month_start"].dt.year == year)]
        if kind == "sum":
            return float(frame[spec["eval"][2]].sum())
        if kind == "ratio":
            denominator = float(frame[spec["eval"][3]].sum())
            if denominator == 0:
                return None
            return float(frame[spec["eval"][2]].sum()) / denominator
        if kind == "variance":
            budget = frame[spec["eval"][3]]
            subset = frame[budget.notna()]
            denominator = float(subset[spec["eval"][3]].sum())
            if denominator == 0:
                return None
            return (float(subset[spec["eval"][2]].sum()) - denominator) / denominator
        last = frame["month_start"].max()
        return float(frame.loc[frame["month_start"] == last, spec["eval"][2]].sum())
    gl = frames["FactGlMonth"].copy()
    gl["account_code"] = gl["account_code"].astype(str)
    gl["year"] = pd.to_datetime(gl["month_start"]).dt.year
    gl = gl[(gl["entity_code"] == entity) & (gl["year"] == year)]
    if kind == "gl_variance":
        account = spec["eval"][1]
        subset = gl[gl["account_code"] == account]
        actual = float(subset["amount_actual"].fillna(0).sum())
        budget = float(subset["amount_budget"].fillna(0).sum())
        if budget == 0:
            return None
        return (actual - budget) / budget
    if kind == "gl_noi":
        return float((gl["amount_actual"].fillna(0) * gl["sign_for_noi"]).sum())
    raise ValueError(kind)


def _tmdl_table(name: str, columns: list[tuple], measures: list[dict]) -> str:
    lines = [f"table {name}"]
    for measure in measures:
        expression = measure["dax"]
        if "\n" in expression:
            lines.append(f"\tmeasure '{measure['name']}' = ```")
            for row in expression.splitlines():
                lines.append("\t\t" + row)
            lines.append("\t\t```")
        else:
            lines.append(f"\tmeasure '{measure['name']}' = {expression}")
        lines.append(f'\t\tformatString: "{measure["format"]}"')
        lines.append(f"\t\tdisplayFolder: {measure['folder']}")
    for column, data_type, source, hidden in columns:
        lines.append(f"\tcolumn {column}" if " " not in column else f"\tcolumn '{column}'")
        lines.append(f"\t\tdataType: {data_type}")
        if hidden:
            lines.append("\t\tisHidden")
        if data_type == "int64" and not hidden:
            lines.append("\t\tsummarizeBy: sum")
        else:
            lines.append("\t\tsummarizeBy: none")
        lines.append(f"\t\tsourceColumn: {source}")
    m_columns = ", ".join(
        '{ "' + source + '", ' + ("Int64.Type" if data_type == "int64" else "type date" if data_type == "dateTime" else "type number" if data_type == "double" else "type text") + " }"
        for _, data_type, source, _ in columns
    )
    lines.extend(
        [
            f"\tpartition {name} = m",
            "\t\tmode: import",
            "\t\tsource =",
            "\t\t\tlet",
            f'\t\t\t    Source = Csv.Document(File.Contents(#"DataRoot" & "{name}.csv"), [Delimiter = ",", Encoding = 65001, QuoteStyle = QuoteStyle.Csv]),',
            "\t\t\t    Promoted = Table.PromoteHeaders(Source, [PromoteAllScalars = true]),",
            f"\t\t\t    Typed = Table.TransformColumnTypes(Promoted, {{{m_columns}}})",
            "\t\t\tin",
            "\t\t\t    Typed",
            "",
        ]
    )
    return "\n".join(lines)


COLUMN_TYPES = {
    "DimDate": [
        ("date_key", "int64", "date_key", True),
        ("full_date", "dateTime", "full_date", False),
        ("year", "int64", "year", False),
        ("quarter", "int64", "quarter", False),
        ("month_num", "int64", "month_num", True),
        ("month_name", "string", "month_name", False),
        ("year_month", "string", "year_month", False),
        ("day_of_month", "int64", "day_of_month", True),
    ],
    "DimEntity": [
        ("entity_key", "int64", "entity_key", True),
        ("entity_code", "string", "entity_code", False),
        ("entity_name", "string", "entity_name", False),
        ("division", "string", "division", False),
    ],
    "DimCommunity": [
        ("community_key", "int64", "community_key", True),
        ("entity_key", "int64", "entity_key", True),
        ("community_code", "string", "community_code", False),
        ("community_name", "string", "community_name", False),
        ("metro", "string", "metro", False),
        ("city", "string", "city", False),
        ("asset_class", "string", "asset_class", False),
    ],
    "DimAccount": [
        ("account_key", "int64", "account_key", True),
        ("account_code", "string", "account_code", False),
        ("account_name", "string", "account_name", False),
        ("statement_line", "string", "statement_line", False),
        ("sign_for_noi", "int64", "sign_for_noi", False),
        ("consolidation", "string", "consolidation", False),
        ("kpi_group", "string", "kpi_group", False),
    ],
    "DimChannel": [
        ("channel_key", "int64", "channel_key", True),
        ("channel_name", "string", "channel_name", False),
    ],
    "FactHomebuildingMonth": [
        ("date_key", "int64", "date_key", True),
        ("entity_key", "int64", "entity_key", True),
        ("community_key", "int64", "community_key", True),
        ("entity_code", "string", "entity_code", True),
        ("community_code", "string", "community_code", True),
        ("month_start", "dateTime", "month_start", False),
        ("lots_available_bom", "int64", "lots_available_bom", False),
        ("lots_released", "int64", "lots_released", False),
        ("lots_offered", "int64", "lots_offered", False),
        ("gross_contracts", "int64", "gross_contracts", False),
        ("cancellations", "int64", "cancellations", False),
        ("net_contracts", "int64", "net_contracts", False),
        ("closings", "int64", "closings", False),
        ("starts", "int64", "starts", False),
        ("closing_revenue", "double", "closing_revenue", False),
        ("closing_cost", "double", "closing_cost", False),
        ("gross_margin_amount", "double", "gross_margin_amount", False),
        ("cycle_time_days_sum", "int64", "cycle_time_days_sum", False),
        ("backlog_homes_eom", "int64", "backlog_homes_eom", False),
        ("backlog_value_eom", "double", "backlog_value_eom", False),
        ("is_active_selling", "int64", "is_active_selling", False),
        ("leads", "int64", "leads", False),
        ("traffic", "int64", "traffic", False),
    ],
    "FactLeasingMonth": [
        ("date_key", "int64", "date_key", True),
        ("entity_key", "int64", "entity_key", True),
        ("community_key", "int64", "community_key", True),
        ("entity_code", "string", "entity_code", True),
        ("community_code", "string", "community_code", True),
        ("month_start", "dateTime", "month_start", False),
        ("units_total", "int64", "units_total", False),
        ("units_occupied", "int64", "units_occupied", False),
        ("billed_rent", "double", "billed_rent", False),
        ("other_income", "double", "other_income", False),
        ("operating_expense", "double", "operating_expense", False),
        ("noi_actual", "double", "noi_actual", False),
        ("noi_budget", "double", "noi_budget", False),
        ("noi_actual_in_budget", "double", "noi_actual_in_budget", True),
        ("delinquent_balance", "double", "delinquent_balance", False),
        ("tradeout_prior_rent", "double", "tradeout_prior_rent", False),
        ("tradeout_delta", "double", "tradeout_delta", False),
        ("tradeout_events", "int64", "tradeout_events", False),
    ],
    "FactLandMonth": [
        ("date_key", "int64", "date_key", True),
        ("entity_key", "int64", "entity_key", True),
        ("community_key", "int64", "community_key", True),
        ("entity_code", "string", "entity_code", True),
        ("community_code", "string", "community_code", True),
        ("month_start", "dateTime", "month_start", False),
        ("lots_delivered", "int64", "lots_delivered", False),
        ("development_cost", "double", "development_cost", False),
        ("development_cost_budget", "double", "development_cost_budget", False),
        ("intercompany_revenue", "double", "intercompany_revenue", False),
    ],
    "FactGlMonth": [
        ("date_key", "int64", "date_key", True),
        ("entity_key", "int64", "entity_key", True),
        ("community_key", "int64", "community_key", True),
        ("account_key", "int64", "account_key", True),
        ("entity_code", "string", "entity_code", True),
        ("community_code", "string", "community_code", True),
        ("account_code", "string", "account_code", True),
        ("sign_for_noi", "int64", "sign_for_noi", True),
        ("month_start", "dateTime", "month_start", False),
        ("amount_actual", "double", "amount_actual", False),
        ("amount_budget", "double", "amount_budget", False),
    ],
    "FactLeadWeek": [
        ("date_key", "int64", "date_key", True),
        ("entity_key", "int64", "entity_key", True),
        ("community_key", "int64", "community_key", True),
        ("channel_key", "int64", "channel_key", True),
        ("entity_code", "string", "entity_code", True),
        ("week_start", "dateTime", "week_start", False),
        ("leads", "int64", "leads", False),
        ("traffic", "int64", "traffic", False),
    ],
}


def write_tmdl() -> None:
    definition = MODEL / "definition"
    tables = definition / "tables"
    roles = definition / "roles"
    tables.mkdir(parents=True, exist_ok=True)
    roles.mkdir(parents=True, exist_ok=True)
    (definition / "database.tmdl").write_text(
        "database MesquiteRangeKPI\n\tcompatibilityLevel: 1567\n\tcompatibilityMode: powerBI\n\tlanguage: 1033\n"
    )
    refs = "\n".join(f"ref table {name}" for name in COLUMN_TYPES)
    role_refs = "\n".join(
        f"ref role {name}" for name in ("Executive", "FinancePartner", "HomebuildingDirector", "LeasingManager", "MarketingAnalyst")
    )
    (definition / "model.tmdl").write_text(
        "model Model\n"
        "\tculture: en-US\n"
        "\tdefaultPowerBIDataSourceVersion: powerBI_V3\n"
        "\tsourceQueryCulture: en-US\n"
        "\tdiscourageImplicitMeasures\n\n"
        f"{refs}\n\n{role_refs}\n"
    )
    (definition / "expressions.tmdl").write_text(
        'expression DataRoot = "REPLACE_WITH_ABSOLUTE_PATH_TO_powerbi/data/" meta [IsParameterQuery=true, Type="Text", IsParameterQueryRequired=true]\n'
    )
    relationships = [
        ("FactHomebuildingMonth", "date_key", "DimDate", "date_key"),
        ("FactHomebuildingMonth", "entity_key", "DimEntity", "entity_key"),
        ("FactHomebuildingMonth", "community_key", "DimCommunity", "community_key"),
        ("FactLeasingMonth", "date_key", "DimDate", "date_key"),
        ("FactLeasingMonth", "entity_key", "DimEntity", "entity_key"),
        ("FactLeasingMonth", "community_key", "DimCommunity", "community_key"),
        ("FactLandMonth", "date_key", "DimDate", "date_key"),
        ("FactLandMonth", "entity_key", "DimEntity", "entity_key"),
        ("FactLandMonth", "community_key", "DimCommunity", "community_key"),
        ("FactGlMonth", "date_key", "DimDate", "date_key"),
        ("FactGlMonth", "entity_key", "DimEntity", "entity_key"),
        ("FactGlMonth", "community_key", "DimCommunity", "community_key"),
        ("FactGlMonth", "account_key", "DimAccount", "account_key"),
        ("FactLeadWeek", "date_key", "DimDate", "date_key"),
        ("FactLeadWeek", "entity_key", "DimEntity", "entity_key"),
        ("FactLeadWeek", "community_key", "DimCommunity", "community_key"),
        ("FactLeadWeek", "channel_key", "DimChannel", "channel_key"),
    ]
    rel_lines = []
    for index, (fact, from_col, dim, to_col) in enumerate(relationships, start=1):
        rel_lines.append(f"relationship rel{index:02d}")
        rel_lines.append(f"\tfromColumn: {fact}.{from_col}")
        rel_lines.append(f"\ttoColumn: {dim}.{to_col}")
        rel_lines.append("")
    (definition / "relationships.tmdl").write_text("\n".join(rel_lines))
    for name, columns in COLUMN_TYPES.items():
        owned = [measure for measure in MEASURES if measure["table"] == name]
        (tables / f"{name}.tmdl").write_text(_tmdl_table(name, columns, owned))
    role_text = {
        "Executive": "role Executive\n\tmodelPermission: read\n",
        "FinancePartner": "role FinancePartner\n\tmodelPermission: read\n",
        "HomebuildingDirector": "role HomebuildingDirector\n\tmodelPermission: read\n\n\ttablePermission DimEntity = [entity_code] = \"HB\"\n",
        "LeasingManager": "role LeasingManager\n\tmodelPermission: read\n\n\ttablePermission DimEntity = [entity_code] = \"MC\"\n",
        "MarketingAnalyst": "role MarketingAnalyst\n\tmodelPermission: read\n\n\ttablePermission DimEntity = [entity_code] = \"HB\" || [entity_code] = \"MC\"\n",
    }
    for name, body in role_text.items():
        (roles / f"{name}.tmdl").write_text(body)
    (MODEL / "definition.pbism").write_text(
        json.dumps(
            {
                "$schema": "https://developer.microsoft.com/json-schemas/fabric/item/semanticModel/definitionProperties/1.0.0/schema.json",
                "version": "4.2",
                "settings": {},
            },
            indent=2,
        )
        + "\n"
    )
    _platform(MODEL / ".platform", "SemanticModel", "Mesquite Range KPI", "c0ffee00-1111-4a4c-8a4c-000000000001")


def write_dax_file() -> None:
    folder = POWERBI / "measures"
    folder.mkdir(parents=True, exist_ok=True)
    lines = [
        "// Governed measures for Mesquite Range KPI.",
        "// Generated from rekpi/powerbi_project.py so the expressions stay aligned with the KPI catalog.",
        "// These are the same expressions embedded in the TMDL model.",
        "",
    ]
    for measure in MEASURES:
        lines.append(f"// kpi: {measure['kpi_id']}  table: {measure['table']}")
        lines.append(f"{measure['name']} =")
        lines.append(measure["dax"])
        lines.append("")
    (folder / "kpi_measures.dax").write_text("\n".join(lines))


def write_theme() -> dict:
    theme = {
        "name": "Mesquite Range",
        "dataColors": ["#1F4E3D", "#C4A35A", "#8C4A3A", "#3D5A4C", "#D8CBB8", "#6B7C6A", "#A65D4E", "#2C3E35"],
        "foreground": "#1C2421",
        "background": "#F7F4EF",
        "tableAccent": "#1F4E3D",
        "good": "#1F4E3D",
        "bad": "#8C4A3A",
        "neutral": "#C4A35A",
    }
    path = POWERBI / "theme" / "mesquite.json"
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(theme, indent=2) + "\n")
    return theme


def _platform(path: Path, kind: str, display: str, logical_id: str) -> None:
    path.write_text(
        json.dumps(
            {
                "$schema": "https://developer.microsoft.com/json-schemas/fabric/gitIntegration/platformProperties/2.0.0/schema.json",
                "metadata": {"type": kind, "displayName": display},
                "config": {"version": "2.0", "logicalId": logical_id},
            },
            indent=2,
        )
        + "\n"
    )


def _literal(value: str) -> dict:
    return {"expr": {"Literal": {"Value": value}}}


def _measure_projection(table: str, measure: str) -> dict:
    return {
        "field": {"Measure": {"Expression": {"SourceRef": {"Entity": table}}, "Property": measure}},
        "queryRef": f"{table}.{measure}",
        "nativeQueryRef": measure,
    }


def _column_projection(table: str, column: str) -> dict:
    return {
        "field": {"Column": {"Expression": {"SourceRef": {"Entity": table}}, "Property": column}},
        "queryRef": f"{table}.{column}",
        "nativeQueryRef": column,
    }


def _visual(name: str, x: int, y: int, width: int, height: int, visual_type: str, query_state: dict, title: str | None = None) -> dict:
    visual = {"visualType": visual_type, "query": {"queryState": query_state}}
    if title:
        visual["visualContainerObjects"] = {
            "title": [{"properties": {"show": _literal("true"), "text": _literal(f"'{title}'")}}]
        }
    return {
        "$schema": "https://developer.microsoft.com/json-schemas/fabric/item/report/definition/visualContainer/2.7.0/schema.json",
        "name": name,
        "position": {"x": x, "y": y, "z": 1000, "width": width, "height": height, "tabOrder": 0},
        "visual": visual,
    }


def write_report(theme: dict) -> None:
    definition = REPORT / "definition"
    pages = definition / "pages"
    pages.mkdir(parents=True, exist_ok=True)
    registered = REPORT / "StaticResources" / "RegisteredResources"
    shared = REPORT / "StaticResources" / "SharedResources" / "BaseThemes"
    registered.mkdir(parents=True, exist_ok=True)
    shared.mkdir(parents=True, exist_ok=True)
    (registered / "mesquite.json").write_text(json.dumps(theme, indent=2) + "\n")
    (shared / "MesquiteBase.json").write_text(json.dumps(theme, indent=2) + "\n")
    (REPORT / "definition.pbir").write_text(
        json.dumps(
            {
                "$schema": "https://developer.microsoft.com/json-schemas/fabric/item/report/definitionProperties/2.0.0/schema.json",
                "version": "4.0",
                "datasetReference": {"byPath": {"path": "../MesquiteRangeKPI.SemanticModel"}},
            },
            indent=2,
        )
        + "\n"
    )
    (definition / "version.json").write_text(
        json.dumps(
            {
                "$schema": "https://developer.microsoft.com/json-schemas/fabric/item/report/definition/versionMetadata/1.0.0/schema.json",
                "version": "2.0.0",
            },
            indent=2,
        )
        + "\n"
    )
    (definition / "pages.json").write_text(
        json.dumps(
            {
                "$schema": "https://developer.microsoft.com/json-schemas/fabric/item/report/definition/pagesMetadata/1.0.0/schema.json",
                "pageOrder": ["executive", "variance"],
                "activePageName": "executive",
            },
            indent=2,
        )
        + "\n"
    )
    (definition / "report.json").write_text(
        json.dumps(
            {
                "$schema": "https://developer.microsoft.com/json-schemas/fabric/item/report/definition/report/3.1.0/schema.json",
                "themeCollection": {
                    "baseTheme": {"name": "MesquiteBase", "reportVersionAtImport": "5.55", "type": "SharedResources"},
                    "customTheme": {"name": "mesquite.json", "reportVersionAtImport": "5.55", "type": "RegisteredResources"},
                },
                "resourcePackages": [
                    {
                        "name": "SharedResources",
                        "type": "SharedResources",
                        "items": [{"name": "MesquiteBase", "path": "BaseThemes/MesquiteBase.json", "type": "BaseTheme"}],
                    },
                    {
                        "name": "RegisteredResources",
                        "type": "RegisteredResources",
                        "items": [{"name": "mesquite.json", "path": "mesquite.json", "type": "CustomTheme"}],
                    },
                ],
                "settings": {"useStylableVisualContainerHeader": True},
            },
            indent=2,
        )
        + "\n"
    )
    executive = [
        ("card-absorption", 20, 70, 240, 110, "FactHomebuildingMonth", "Absorption Rate", "Absorption"),
        ("card-pace", 276, 70, 240, 110, "FactHomebuildingMonth", "Sales Pace", "Sales pace"),
        ("card-cancel", 532, 70, 240, 110, "FactHomebuildingMonth", "Cancellation Rate", "Cancellation rate"),
        ("card-margin", 788, 70, 240, 110, "FactHomebuildingMonth", "Gross Margin per Closing", "Margin per closing"),
        ("card-occupancy", 20, 196, 240, 110, "FactLeasingMonth", "Occupancy Rate", "Occupancy"),
        ("card-noi", 276, 196, 240, 110, "FactLeasingMonth", "NOI vs Budget", "NOI vs budget"),
    ]
    _write_page(
        "executive",
        "Executive KPI",
        [_visual(name, x, y, w, h, "card", {"Values": {"projections": [_measure_projection(table, measure)]}}, title) for name, x, y, w, h, table, measure, title in executive]
        + [
            _visual(
                "line-net-contracts",
                20,
                330,
                760,
                360,
                "lineChart",
                {
                    "Category": {"projections": [_column_projection("DimDate", "year_month")]},
                    "Y": {"projections": [_measure_projection("FactHomebuildingMonth", "Net Contracts")]},
                },
                "Net contracts",
            ),
            _visual(
                "slicer-year",
                800,
                330,
                220,
                200,
                "slicer",
                {"Values": {"projections": [_column_projection("DimDate", "year")]}},
                "Year",
            ),
            _visual(
                "slicer-division",
                1040,
                330,
                220,
                200,
                "slicer",
                {"Values": {"projections": [_column_projection("DimEntity", "division")]}},
                "Division",
            ),
        ],
    )
    _write_page(
        "variance",
        "Variance and drilldown",
        [
            _visual(
                "column-noi",
                20,
                70,
                760,
                300,
                "clusteredColumnChart",
                {
                    "Category": {"projections": [_column_projection("DimCommunity", "community_name")]},
                    "Y": {"projections": [_measure_projection("FactLeasingMonth", "NOI Actual"), _measure_projection("FactLeasingMonth", "NOI vs Budget")]},
                },
                "NOI by property",
            ),
            _visual(
                "table-communities",
                20,
                390,
                1000,
                300,
                "tableEx",
                {
                    "Values": {
                        "projections": [
                            _column_projection("DimCommunity", "community_name"),
                            _measure_projection("FactHomebuildingMonth", "Sales Pace"),
                            _measure_projection("FactHomebuildingMonth", "Absorption Rate"),
                            _measure_projection("FactHomebuildingMonth", "Cancellation Rate"),
                            _measure_projection("FactLeasingMonth", "Occupancy Rate"),
                            _measure_projection("FactLeasingMonth", "Delinquency Rate"),
                        ]
                    }
                },
                "Community drilldown",
            ),
            _visual(
                "slicer-metro",
                1040,
                70,
                220,
                280,
                "slicer",
                {"Values": {"projections": [_column_projection("DimCommunity", "metro")]}},
                "Metro",
            ),
        ],
    )
    _platform(REPORT / ".platform", "Report", "Mesquite Range KPI", "c0ffee00-1111-4a4c-8a4c-000000000002")
    PBIP.write_text(
        json.dumps(
            {
                "$schema": "https://developer.microsoft.com/json-schemas/fabric/pbip/pbipProperties/1.0.0/schema.json",
                "version": "1.0",
                "artifacts": [{"report": {"path": "MesquiteRangeKPI.Report"}}],
                "settings": {"enableAutoRecovery": True},
            },
            indent=2,
        )
        + "\n"
    )
    (POWERBI_DATA / "README.md").write_text(
        f"""# Star-schema extracts for {COMPANY}

These CSVs are the import source for `MesquiteRangeKPI.pbip`.

Before refreshing in Power BI Desktop, set the model parameter `DataRoot` to the absolute path of this folder, with a trailing slash. The parameter is shipped as `REPLACE_WITH_ABSOLUTE_PATH_TO_powerbi/data/` because a PBIP file cannot know the machine it will be opened on.

The semantic model, relationships, row-level security roles, and DAX measures are already in the project. This environment cannot execute Power BI Desktop, so the report pages have not been rendered by Desktop. `docs/images/powerbi_executive_mockup.png` and `docs/images/powerbi_variance_mockup.png` are Python mockups of those pages, drawn from the same KPI results.
"""
    )


def _write_page(name: str, display: str, visuals: list[dict]) -> None:
    page = REPORT / "definition" / "pages" / name
    visual_root = page / "visuals"
    visual_root.mkdir(parents=True, exist_ok=True)
    (page / "page.json").write_text(
        json.dumps(
            {
                "$schema": "https://developer.microsoft.com/json-schemas/fabric/item/report/definition/page/2.1.0/schema.json",
                "name": name,
                "displayName": display,
                "displayOption": "FitToPage",
                "width": 1280,
                "height": 720,
            },
            indent=2,
        )
        + "\n"
    )
    for visual in visuals:
        folder = visual_root / visual["name"]
        folder.mkdir(parents=True, exist_ok=True)
        (folder / "visual.json").write_text(json.dumps(visual, indent=2) + "\n")


def export_powerbi(con: duckdb.DuckDBPyConnection) -> None:
    POWERBI.mkdir(parents=True, exist_ok=True)
    export_frames(con)
    write_tmdl()
    write_dax_file()
    theme = write_theme()
    write_report(theme)
