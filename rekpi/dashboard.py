"""Executive dashboard over the governed warehouse.

Run from the repo root after `python -m rekpi run-all`:

    streamlit run rekpi/dashboard.py
"""

from __future__ import annotations

import duckdb
import pandas as pd
import plotly.graph_objects as go
import streamlit as st

from rekpi.agent import answer_question
from rekpi.metrics import format_value, kpi_by_id, load_catalog, run_kpi
from rekpi.paths import WAREHOUSE
from rekpi.quality import run_checks
from rekpi.reference import ROLES

st.set_page_config(page_title="Mesquite Range KPI", layout="wide")
GREEN = "#1F4E3D"
CLAY = "#8C4A3A"
GOLD = "#C4A35A"
INK = "#1C2421"


def _connect():
    if not WAREHOUSE.exists():
        return None
    return duckdb.connect(str(WAREHOUSE), read_only=True)


def _period(year: str) -> tuple[str, str]:
    if year == "2026":
        return "2026-01-01", "2026-12-01"
    return f"{year}-01-01", f"{int(year) + 1}-01-01"


def _metric(con, catalog, kpi_id: str, year: str):
    kpi = kpi_by_id(catalog, kpi_id)
    start, end = _period(year)
    result = run_kpi(con, kpi, entity_codes=list(kpi["entity_codes"]), start=start, end=end)
    return format_value(kpi, result["value"]), kpi


def _line(frame: pd.DataFrame, x: str, y: str, name: str, color: str) -> go.Figure:
    figure = go.Figure()
    figure.add_trace(go.Scatter(x=frame[x], y=frame[y], name=name, line={"color": color, "width": 2}))
    figure.update_layout(
        margin={"l": 10, "r": 10, "t": 10, "b": 10},
        height=320,
        paper_bgcolor="#F7F4EF",
        plot_bgcolor="#F7F4EF",
        font={"color": INK},
        legend={"orientation": "h"},
    )
    return figure


def main() -> None:
    con = _connect()
    st.title("Mesquite Range Partners")
    st.caption("Synthetic multi-entity KPI warehouse. Figures come from the governed views, not from a hand-typed table.")
    if con is None:
        st.error("No warehouse yet. From the repo root run `python -m rekpi run-all`.")
        return
    catalog = load_catalog()
    page = st.sidebar.radio(
        "View",
        ["Executive", "Division", "Variance and anomalies", "Data quality", "Ask"],
    )
    year = st.sidebar.selectbox("Year", ["2025", "2024", "2026"], index=0)
    if page == "Executive":
        _executive(con, catalog, year)
    elif page == "Division":
        _division(con, year)
    elif page == "Variance and anomalies":
        _variance(con)
    elif page == "Data quality":
        _quality(con)
    else:
        _ask(con)
    con.close()


def _executive(con, catalog, year: str) -> None:
    ids = [
        ("sales_pace", "Sales pace"),
        ("absorption_rate", "Absorption"),
        ("cancellation_rate", "Cancellation rate"),
        ("gross_margin_per_closing", "Margin / closing"),
        ("occupancy_rate", "Occupancy"),
        ("noi_variance_pct", "NOI vs budget"),
    ]
    columns = st.columns(3)
    for index, (kpi_id, label) in enumerate(ids):
        display, kpi = _metric(con, catalog, kpi_id, year)
        columns[index % 3].metric(label, display)
        columns[index % 3].caption(kpi["formula_plain"])
    st.info(
        "Rates are ratios of sums for the selected year. 2026 stops at 30 November. "
        "Margin is operational, on the close date, and will not match GL 4100 in a cutoff month."
    )
    sales = con.execute(
        """
        SELECT month_start, SUM(net_contracts) AS net_contracts
        FROM analytics.vw_homebuilding_monthly
        GROUP BY 1 ORDER BY 1
        """
    ).fetchdf()
    st.plotly_chart(_line(sales, "month_start", "net_contracts", "Net contracts", GREEN), use_container_width=True)
    noi = con.execute(
        """
        SELECT month_start, SUM(noi_actual) AS actual, SUM(noi_budget) AS budget
        FROM analytics.vw_leasing_monthly
        GROUP BY 1 ORDER BY 1
        """
    ).fetchdf()
    figure = _line(noi, "month_start", "actual", "NOI actual", GREEN)
    figure.add_trace(go.Scatter(x=noi["month_start"], y=noi["budget"], name="NOI budget", line={"color": GOLD, "width": 2}))
    figure.update_yaxes(rangemode="tozero")
    st.plotly_chart(figure, use_container_width=True)
    st.caption(
        "The budget line steps down in April 2025 because the Knox Street rental budget was nulled by the scale rule. "
        "The other properties' budgets are still in the total. The line is drawn from zero so that dip is not mistaken for a collapse."
    )


def _division(con, year: str) -> None:
    division = st.selectbox("Division", ["Homebuilding", "Living", "Land"])
    start, end = _period(year)
    if division == "Homebuilding":
        frame = con.execute(
            """
            SELECT community_name, metro,
                   SUM(net_contracts) AS net_contracts,
                   SUM(closings) AS closings,
                   SUM(cancellations) * 1.0 / NULLIF(SUM(gross_contracts), 0) AS cancellation_rate,
                   SUM(net_contracts) * 1.0 / NULLIF(SUM(lots_offered), 0) AS absorption_rate,
                   SUM(gross_margin_amount) / NULLIF(SUM(closings), 0) AS margin_per_closing
            FROM analytics.vw_homebuilding_monthly
            WHERE month_start >= ? AND month_start < ?
            GROUP BY 1, 2
            ORDER BY 1
            """,
            [start, end],
        ).fetchdf()
    elif division == "Living":
        frame = con.execute(
            """
            SELECT community_name, metro, asset_class,
                   SUM(units_occupied) * 1.0 / NULLIF(SUM(units_total), 0) AS occupancy_rate,
                   SUM(delinquent_balance) * 1.0 / NULLIF(SUM(billed_rent), 0) AS delinquency_rate,
                   SUM(tradeout_delta) * 1.0 / NULLIF(SUM(tradeout_prior_rent), 0) AS lease_trade_out,
                   SUM(noi_actual) AS noi_actual,
                   (SUM(CASE WHEN noi_budget IS NOT NULL THEN noi_actual END) - SUM(noi_budget))
                       / NULLIF(SUM(noi_budget), 0) AS noi_variance
            FROM analytics.vw_leasing_monthly
            WHERE month_start >= ? AND month_start < ?
            GROUP BY 1, 2, 3
            ORDER BY 1
            """,
            [start, end],
        ).fetchdf()
    else:
        frame = con.execute(
            """
            SELECT community_name, metro,
                   SUM(lots_delivered) AS lots_delivered,
                   SUM(development_cost) AS development_cost,
                   SUM(intercompany_revenue) AS intercompany_revenue
            FROM analytics.vw_land_monthly
            WHERE month_start >= ? AND month_start < ?
            GROUP BY 1, 2
            ORDER BY 1
            """,
            [start, end],
        ).fetchdf()
    st.dataframe(frame, use_container_width=True)
    st.caption("Intercompany lot revenue is not added to home closing revenue. A blank NOI variance means the budget was incomplete.")


def _variance(con) -> None:
    st.subheader("NOI more than 10% under budget")
    misses = con.execute(
        """
        SELECT community_name, CAST(month_start AS VARCHAR) AS month_start,
               ROUND(noi_actual, 0) AS noi_actual, ROUND(noi_budget, 0) AS noi_budget,
               ROUND((noi_actual - noi_budget) / noi_budget, 3) AS variance
        FROM analytics.vw_leasing_monthly
        WHERE noi_budget IS NOT NULL
          AND (noi_actual - noi_budget) / noi_budget <= -0.10
        ORDER BY variance
        """
    ).fetchdf()
    st.dataframe(misses, use_container_width=True)
    st.caption("These rows are also in the human-review queue. A miss against a flat budget can be timing.")
    st.subheader("Anomaly flags")
    flags = con.execute(
        """
        SELECT community_name, kpi_id, period_start, ROUND(value, 4) AS value,
               ROUND(z_score, 2) AS z_score, z_flag, iqr_flag, method
        FROM analytics.vw_anomaly_flag
        ORDER BY kpi_id, community_name, period_start
        """
    ).fetchdf()
    if flags.empty:
        st.warning("No anomaly view yet. Run `python -m rekpi run-all`.")
    else:
        st.dataframe(flags, use_container_width=True, height=360)
    st.caption("A flag is a break from that series' own prior 12 periods. It is not a cause and not a forecast.")
    bridge = con.execute(
        "SELECT SUM(event_revenue) AS event_revenue, SUM(gl_revenue) AS gl_revenue, SUM(in_transit_revenue) AS in_transit FROM analytics.vw_home_gl_bridge"
    ).fetchdf()
    st.subheader("Home closing revenue bridge")
    st.dataframe(bridge, use_container_width=True)
    st.caption("In transit is November closings on or after the 27th. That is the entire gap between event-dated revenue and GL 4100.")


def _quality(con) -> None:
    checks = run_checks(con)
    frame = pd.DataFrame(checks)
    passed = int(frame["passed"].sum())
    st.metric("Checks passed", f"{passed} of {len(frame)}")
    st.dataframe(frame[["id", "name", "passed", "detail"]], use_container_width=True)
    if passed != len(frame):
        st.error("The data product is not ready to show. Read the failing detail before using the KPI page.")
    else:
        st.success("Warehouse checks passed. Alerts still wait in the human-review queue.")


def _ask(con) -> None:
    role = st.selectbox("Role", list(ROLES), format_func=lambda item: f"{item} — {ROLES[item]}")
    question = st.text_input("Question", "What was occupancy in 2025?")
    if st.button("Ask", type="primary"):
        payload = answer_question(con, question, role)
        st.write(f"**{payload['decision']}.** {payload['reason']}")
        for answer in payload["answers"]:
            st.subheader(answer.get("display", answer["kpi_name"]))
            st.write(answer["sentence"])
            st.markdown("**Definition**")
            st.write(answer["definition"])
            st.markdown("**SQL**")
            st.code(answer["sql"], language="sql")
            st.caption("Parameters: " + ", ".join(str(item) for item in answer["params"]))
            st.markdown("**What this does not mean**")
            st.write(answer["caveats"])
        if not payload["answers"]:
            st.caption("No metric value was returned.")


if __name__ == "__main__":
    main()
else:
    main()
