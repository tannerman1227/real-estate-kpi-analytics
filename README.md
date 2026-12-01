# Real Estate KPI Analytics

## Key takeaway

This project takes messy source files for a fictional multi-entity Texas real estate company and turns them into one governed set of KPIs, a star-schema warehouse, a Power BI model, and a reporting assistant that can only answer from those KPIs.

On the synthetic 2025 results, homebuilding sales pace was 2.70 net contracts per community-month, down from 3.91 in 2024, and gross margin per closing was $92,639. Living occupancy was 94.4%, and NOI was 1.3% ahead of budget.

14 of 14 data-quality checks passed, and the assistant answered 22 of 22 test questions. A leasing manager who asks for homebuilding margin gets no number.

The company and the data are synthetic. The Power BI file is a real project; the Power BI pictures below are mockups, because this repo was built where Power BI Desktop does not run.

## What's in it

- **SQL warehouse.** Staging, a star schema, and reusable views. [Notes for Snowflake](docs/snowflake.md).
- **KPI catalog.** One definition per metric, and the SQL is generated from it. [Dictionary](docs/kpi_dictionary.md).
- **Data quality checks.** Row counts, ties to the general ledger, and a bad budget row that is rejected rather than guessed. [Release report](outputs/release_validation.md).
- **Analysis.** Trends, budget variance, and anomalies, with what each number does not mean. [Write-up](outputs/analysis/analysis_report.md).
- **Power BI.** A project you can open in Desktop: model, relationships, DAX measures, and two report pages. [How to open it](docs/powerbi.md).
- **AI assistant.** Answers business questions from the catalog only, shows the SQL, and respects role access. [Sample answers](outputs/sample_agent_answers.md).

The longer map of what each piece is for, and the full result list, is in the [project guide](docs/project_guide.md).

## Screenshots

![Executive dashboard](docs/images/dashboard_executive.png)

![Power BI executive page mockup, drawn from the same KPI results](docs/images/powerbi_executive_mockup.png)

![Assistant answer, with the SQL it used](docs/images/dashboard_ask.png)

## How to run

```bash
pip install -r requirements.txt
python -m rekpi run-all
streamlit run rekpi/dashboard.py
```

Use `python3` if `python` is not on your PATH. `make all` does the same rebuild.

## About me

Tanner Allred, Houston. MS Data Analytics, Western Governors University. BS Economics, University of Utah. This repository is a synthetic portfolio project. [GitHub](https://github.com/tannerman1227) · [LinkedIn](https://www.linkedin.com/in/tanner-allred-503236187)
