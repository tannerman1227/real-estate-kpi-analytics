# Real Estate KPI Analytics

## Key takeaway

This project takes messy source files for a fictional multi-entity Texas real estate company and turns them into one governed set of KPIs, a star-schema warehouse, a Power BI model, and a reporting assistant that can only answer from those KPIs.

On the synthetic 2025 results, homebuilding sales pace was 2.70 net contracts per community-month, down from 3.91 in 2024, and gross margin per closing was $92,639. Living occupancy was 94.4%, and NOI was 1.3% ahead of budget.

14 of 14 data-quality checks passed, and the assistant answered 22 of 22 test questions. A leasing manager who asks for homebuilding margin gets no number.

The company and the data are synthetic. The Power BI pictures on this page are mockups; the Power BI project file is real. Deeper notes are in the [project guide](docs/project_guide.md).

## Results at a glance

These are the same figures the warehouse writes to `outputs/headline.json`. A rate is rebuilt from the totals, not averaged across communities. 2026 in the charts runs through November.

| KPI | 2024 | 2025 |
| --- | --- | --- |
| Sales pace (net contracts per community-month) | 3.91 | 2.70 |
| Absorption | 5.4% | 2.7% |
| Cancellation rate | 6.0% | 14.0% |
| Gross margin per closing | $111,039 | $92,639 |
| Occupancy | 94.7% | 94.4% |
| NOI vs budget | 1.7% | 1.3% |

The company-level NOI beat hides a property that missed budget. The charts below are there so a division total is not the only view.

![Sales pace by community and year](docs/images/readme/sales_pace_by_community.png)

Pace fell in 2025 at most communities and recovered unevenly in 2026. Hill Country Reserve stays slower because it is a small community selling through a short lot list, not because the whole division did.

![Cancellation rate by month](docs/images/readme/cancellation_trend.png)

The 2025 rate of 14.0% is the year added up, not a typical month. Cancellations land in the month they are dated, so a spike does not restate the month the contract was written.

![2025 NOI versus budget by property](docs/images/readme/noi_variance.png)

NOI was 1.3% ahead of budget for Living as a whole. Knox Street Lofts and Pearl District Flats were behind. A property that beats a flat budget by a wide margin, such as the retail asset, can cover a miss somewhere else.

![Occupancy by month](docs/images/readme/occupancy_trend.png)

Occupancy stayed in a narrow band around the 2025 result of 94.4%. The line is unit occupancy, weighted toward larger properties. It does not say the rent was collected.

![Knox Street Lofts delinquency, with points the anomaly screen flagged](docs/images/readme/anomaly_flags.png)

The screen compares each month with that property's own prior year. The late-2025 jump at Knox Street is the cluster worth a look. A single dot is not a finding, and a flag is not a cause.

![Data-quality checks](docs/images/readme/quality_checks.png)

14 of 14 checks passed. That includes a budget amount that arrived in thousands and was rejected instead of being "fixed," and home-closing revenue that ties to the general ledger except for a named timing gap.

![Monthly gap between close-date revenue and GL account 4100](docs/images/readme/gl_bridge.png)

Close-date revenue for the whole window is $398,849,149. The general ledger recognized $397,283,185. The bars are closings the books moved into the next month. They add up to $1,565,964, which is still in transit because those November closings fall on or after the 27th.

## How the pieces connect

A source file is not a metric. The flow below is the rule: clean and conform the extracts, publish one star schema, and let the catalog be the only way out to a dashboard, a Power BI model, or the assistant.

```mermaid
flowchart LR
    raw[Source extracts] --> stage[Staging and crosswalks]
    stage --> star[Star schema]
    star --> views[Approved views]
    views --> catalog[KPI catalog]
    catalog --> dash[Dashboard]
    catalog --> pbi[Power BI]
    catalog --> agent[AI assistant]
```

The assistant is not allowed to skip the catalog and write its own query against the raw files. A new question that the catalog cannot answer needs a new definition, not a one-off SQL statement. The [source-to-target map](docs/source_to_target.md) lists each extract and the defect the staging rule is there to catch.

## Star schema

Homebuilding, land, and living share date, entity, and community. The general ledger also uses account. Facts are not joined to each other, so a margin number and an occupancy number can sit on the same page without being added together.

```mermaid
erDiagram
    DimDate ||--o{ FactHomebuildingMonth : date_key
    DimEntity ||--o{ FactHomebuildingMonth : entity_key
    DimCommunity ||--o{ FactHomebuildingMonth : community_key
    DimDate ||--o{ FactLeasingMonth : date_key
    DimEntity ||--o{ FactLeasingMonth : entity_key
    DimCommunity ||--o{ FactLeasingMonth : community_key
    DimDate ||--o{ FactLandMonth : date_key
    DimEntity ||--o{ FactLandMonth : entity_key
    DimCommunity ||--o{ FactLandMonth : community_key
    DimDate ||--o{ FactGlMonth : date_key
    DimEntity ||--o{ FactGlMonth : entity_key
    DimCommunity ||--o{ FactGlMonth : community_key
    DimAccount ||--o{ FactGlMonth : account_key
```

The reusable view the reports and the assistant read is `analytics.vw_homebuilding_monthly`. It joins the fact to those shared dimensions once, so nobody rewrites the joins for each question. This is the real join, cut down to the columns that make sales pace. The full statement is in [sql/30_analytics/01_views.sql](sql/30_analytics/01_views.sql).

```sql
SELECT
    c.community_name,
    d.year,
    f.net_contracts,
    f.is_active_selling
FROM mart.fact_homebuilding_month f
JOIN mart.dim_community c ON c.community_key = f.community_key
JOIN mart.dim_entity e ON e.entity_key = f.entity_key
JOIN mart.dim_date d ON d.date_key = f.date_key;
```

Sales pace is then `SUM(net_contracts) / SUM(is_active_selling)` on that view. Dividing after the sum is what keeps a small community from counting the same as a large one when someone wants the division rate.

## One definition for every KPI

The catalog is the semantic layer. The dictionary, the assistant, and the Power BI measures are generated from it, so "sales pace" cannot mean one thing in a dashboard and another thing in an answer. This is the sales-pace entry, shortened. The full file is [metrics/kpi_catalog.yml](metrics/kpi_catalog.yml), and the generated dictionary is [docs/kpi_dictionary.md](docs/kpi_dictionary.md).

```yaml
id: sales_pace
name: Sales Pace
grain: community-month
aggregation: ratio_of_sums
numerator: net_contracts
denominator: is_active_selling
source_view: analytics.vw_homebuilding_monthly
formula_plain: SUM(net_contracts) / SUM(is_active_selling)
```

Each entry also names an owner, the roles allowed to see it, and the caveats. Absorption, for example, is not an annualized rate, and backlog is the last month in the window rather than a sum of the months.

## The assistant shows its work

The assistant matches the question to a catalog metric, checks the role, and runs only the SQL for that metric. It returns the number, the definition, and the statement. It does not invent a query.

**Executive:** "What was homebuilding absorption in 2025?"

Answer: 2.7%. Parameters are `2025-01-01`, `2026-01-01`, and `HB`.

```sql
SELECT
    SUM(net_contracts) AS numerator,
    SUM(lots_offered) AS denominator,
    SUM(net_contracts) * 1.0 / NULLIF(SUM(lots_offered), 0) AS value
FROM analytics.vw_homebuilding_monthly
WHERE month_start >= ?
  AND month_start < ?
  AND entity_code IN (?)
```

**Leasing manager:** "What was gross margin per closing in 2025?"

Answer: denied. The leasing_manager role cannot see Gross Margin per Closing. No figure is returned.

That refusal is the control. Power BI row-level security limits which entities a person sees. It does not hide a measure. The assistant does. More answers are in [outputs/sample_agent_answers.md](outputs/sample_agent_answers.md). Alerts wait in a review queue until a person accepts them.

## Dashboard and Power BI

The Streamlit app reads the same views as the assistant: an executive page, a division drilldown, variance and anomalies, the check list, and a box where you pick a role and ask a question.

![Executive dashboard](docs/images/dashboard_executive.png)

![Variance and the revenue bridge in the dashboard](docs/images/dashboard_variance.png)

![An answer, with the SQL beside it](docs/images/dashboard_ask.png)

The Power BI artifact is a project you can open in Desktop: [powerbi/MesquiteRangeKPI.pbip](powerbi/MesquiteRangeKPI.pbip), with a TMDL model, relationships, DAX measures, and two report pages. These two pictures were drawn in Python from the same KPI results, because Power BI Desktop was not available when the project was built. They are mockups, not screenshots of Desktop. Set the `DataRoot` parameter to your `powerbi/data` folder before refresh. [How to open it](docs/powerbi.md).

![Power BI executive page mockup](docs/images/powerbi_executive_mockup.png)

![Power BI variance page mockup](docs/images/powerbi_variance_mockup.png)

## How to run

```bash
pip install -r requirements.txt
python -m rekpi run-all
streamlit run rekpi/dashboard.py
```

Use `python3` if `python` is not on your PATH. `make all` does the same rebuild. The charts on this page are rewritten by that command.

## About me

Tanner Allred, Houston. MS Data Analytics, Western Governors University. BS Economics, University of Utah. This repository is a synthetic portfolio project. [GitHub](https://github.com/tannerman1227) · [LinkedIn](https://www.linkedin.com/in/tanner-allred-503236187)
