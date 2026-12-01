# Real Estate KPI Analytics

A vertically integrated real estate operator does not have one number for "how the business is doing." Homebuilding cares about sales pace, cancellations, backlog, and margin per closing. Land cares about lots delivered and development spend. Leasing cares about occupancy, trade-out, delinquency, and NOI against budget. Finance has to keep those from being added together when one of them is an intercompany lot transfer, and from being believed when a source file is wrong.

This repo is a governed metrics layer and a reporting assistant for a fictional Texas company, Mesquite Range Partners, with a homebuilding entity, a land entity, and a multifamily and retail entity. The data is synthetic, seed 1227, through 30 November 2026. It is built for a hiring team that wants to see SQL, a dimensional model, KPI definitions that stay the same across divisions, validation, a BI semantic model, and an assistant that can show its work.

## Headline results

These sentences are copied from `outputs/headline.json`, which `python -m rekpi run-all` writes from the warehouse.

In 2025, homebuilding sales pace was 2.70 net contracts per active community-month, down from 3.91 in 2024.

2025 absorption was 2.7%, compared with 5.4% in 2024. Absorption is net contracts divided by lots offered (beginning inventory plus releases), not an annualized rate and not an average of community rates.

The 2025 cancellation rate was 14.0%, compared with 6.0% in 2024. Cancellations are dated in the cancel month, so this is not a cohort fallout rate.

Gross margin per closing was $92,639 in 2025 and $111,039 in 2024, on the operational close date, before overhead, marketing, and interest.

Average contract-to-close cycle time was 155.6 days in 2025 and 139.7 days in 2024.

Living occupancy in 2025 was 94.4% and delinquency was 2.1% of billed rent.

2025 NOI versus budget was 1.3% after dropping the one property-month whose budget failed the scale rule.

Knox Street Lofts delinquency was 6.8% in August 2025, and NOI that month was -13.0% versus budget.

Domain Yard lease trade-out was -3.0% in the first half of 2026 and 4.5% in the second half. The full-year 2026 rate was 3.6%.

Home-closing revenue recognized in the GL is $397,283,185. Event-dated closing revenue is $398,849,149. The $1,565,964 difference is November 2026 closings on or after the 27th, still in transit.

Backlog value at 30 November 2026 was $62,422,614.

12 contracts with community code ZZUNK and 2 contracts with a cancel date after the close date were quarantined and are in neither the facts nor the GL.

The governed-agent evaluation passed 22 of 22 scripted questions.

14 of 14 data-quality checks passed, including the home-revenue bridge and the budget-scale rejection.

The entity-level NOI beat is not "every property made budget." The full-year trade-out is not "rents were flat." Both of those readings are taken apart in [`outputs/analysis/analysis_report.md`](outputs/analysis/analysis_report.md).

![Net contracts by month](docs/images/net_contracts.png)

![Delinquency at Knox Street Lofts against the other Living properties](docs/images/delinquency.png)

## What a hiring team can inspect

| What the role asks for | Where it is |
| --- | --- |
| Turn a business question into a grain, a definition, and a source-to-target path | [`docs/source_to_target.md`](docs/source_to_target.md), [`metrics/kpi_catalog.yml`](metrics/kpi_catalog.yml) |
| SQL that stages, conforms, and shapes | [`sql/`](sql/) run by `rekpi/warehouse.py` on DuckDB. Snowflake notes in [`docs/snowflake.md`](docs/snowflake.md) |
| A star schema and reusable views | `mart.dim_*`, `mart.fact_*`, `analytics.vw_*` |
| KPIs with one definition across entities | [`docs/kpi_dictionary.md`](docs/kpi_dictionary.md), generated from the catalog |
| Validation, reconciliation, UAT | [`outputs/release_validation.md`](outputs/release_validation.md), [`docs/uat_checklist.md`](docs/uat_checklist.md) |
| A BI semantic model | [`powerbi/MesquiteRangeKPI.pbip`](powerbi/MesquiteRangeKPI.pbip) and [`docs/powerbi.md`](docs/powerbi.md) |
| Variance and anomaly commentary that says what a number is not | [`outputs/analysis/analysis_report.md`](outputs/analysis/analysis_report.md) |
| An assistant that cites the metric and the SQL, and that a leasing manager cannot use to read homebuilding margin | `rekpi/agent.py`, [`outputs/sample_agent_answers.md`](outputs/sample_agent_answers.md) |
| Access, ownership, and limits | [`docs/governance.md`](docs/governance.md) |

## Power BI

The Power BI artifact is a project, not a slide. Open [`powerbi/MesquiteRangeKPI.pbip`](powerbi/MesquiteRangeKPI.pbip) in a current Power BI Desktop. The semantic model is TMDL: star-schema tables imported from `powerbi/data`, relationships on date, entity, community, account, and channel, DAX measures for the catalog KPIs, and row-level security roles for the same entity split the agent uses. The report definition is PBIR, with an executive page and a variance page. The measures are also in [`powerbi/measures/kpi_measures.dax`](powerbi/measures/kpi_measures.dax). A test evaluates that DAX against the exported tables and checks it against the SQL KPI results. That test does not execute the Power BI engine.

Desktop is not installed in this environment, so the pictures below are Python mockups of those two pages, drawn from the governed queries. They are not screenshots of a rendered report. Set the model parameter `DataRoot` to the absolute path of `powerbi/data/` before refresh. The placeholder path will not resolve on your machine. Details are in [`docs/powerbi.md`](docs/powerbi.md).

![Mockup of the executive PBIR page](docs/images/powerbi_executive_mockup.png)

![Mockup of the variance PBIR page](docs/images/powerbi_variance_mockup.png)

## Dashboard

`streamlit run rekpi/dashboard.py` reads the same views: an executive year, a division drilldown, variance and anomaly flags, the data-quality checks, and the agent with the role selected in the sidebar.

![Executive dashboard](docs/images/dashboard_executive.png)

![Variance and anomalies](docs/images/dashboard_variance.png)

![Data-quality status](docs/images/dashboard_quality.png)

![Governed agent answer, with the SQL and the caveat](docs/images/dashboard_ask.png)

## How to run

From a fresh clone, with Python 3.11 or newer:

```bash
pip install -r requirements.txt
python -m rekpi run-all
pytest -q
streamlit run rekpi/dashboard.py
```

If the `python` command is not on your PATH, use `python3`. `make all` and `make test` call `python3`.

`run-all` regenerates the extracts, builds the DuckDB warehouse, writes the dictionary, the source-to-target map, the release report, the analysis, the Power BI project, the review queue, and the agent evaluation. The seed is fixed, so a second run produces the same files.

Ask one question:

```bash
python -m rekpi ask --role leasing_manager "What was occupancy in 2025?"
python -m rekpi ask --role leasing_manager "What was gross margin per closing in 2025?"
```

The second one is denied and returns no figure. A sample of both is in [`outputs/sample_agent_answers.md`](outputs/sample_agent_answers.md).

An optional LLM will rephrase a sentence that was already computed if `REKPI_LLM_API_KEY` or `OPENAI_API_KEY` is set. No key is stored in the repo. With no key, the deterministic catalog answer is the answer.

## Layout

- `rekpi/generate.py` writes messy extracts and the clean control totals.
- `sql/` is staging, then dimensions and facts, then the approved views.
- `metrics/kpi_catalog.yml` is the semantic layer. SQL for a question is compiled from it.
- `rekpi/agent.py` matches intent, checks the role, runs that SQL, and returns the definition with the statement.
- `outputs/review_queue/pending.json` holds the monthly summary and the variance alerts until someone runs `python -m rekpi review`.

## About me

Tanner Allred, Houston. MS Data Analytics, Western Governors University. BS Economics, University of Utah. This repository is a synthetic portfolio project. [GitHub](https://github.com/tannerman1227) · [LinkedIn](https://www.linkedin.com/in/tanner-allred-503236187)
