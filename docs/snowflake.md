# Snowflake notes

The warehouse runs on DuckDB so a clone does not need an account. The model SQL is written in the overlap of DuckDB and Snowflake: `SELECT`, `JOIN`, `GROUP BY`, `CASE`, `CAST`, `COALESCE`, `NULLIF`, `DATE_TRUNC`, `EXTRACT`, window functions, and `ROW_NUMBER`.

Two spots are DuckDB-shaped on purpose. Both are called out in the SQL files.

| DuckDB in this repo | Snowflake equivalent |
| --- | --- |
| `TRY_STRPTIME(text, '%m/%d/%Y')` for the mixed source dates | `TRY_TO_DATE(text, 'MM/DD/YYYY')` and `TRY_TO_DATE(text, 'YYYYMMDD')` |
| `GENERATE_SERIES` for `mart.dim_date` | A permanent calendar table, or `DATEADD` plus `GENERATOR` |
| `DATE_TRUNC('week', ...)` | Set `WEEK_START = 1` so weeks stay Monday-based, matching the marketing extract |

`DATE - DATE` is the day count on both engines and is what cycle time uses.

## How this would be published

- Land the CSV extracts in a stage and `COPY INTO` the `raw` tables. The Python loader (`read_csv` with `all_varchar`) is the local stand-in for that.
- Keep `staging`, `mart`, and `analytics` as separate schemas. Grant analysts `SELECT` on `analytics` only.
- Publish `analytics.vw_*` as **secure views** so the definition is not visible to consumers and so the views can be shared.
- Put a **row access policy** on `mart.dim_entity` (or on each fact) mapping the session role to `entity_code`, using the same matrix as `docs/governance.md`.
- Put a **masking policy** on `gross_margin_amount`, `closing_revenue`, and `noi_actual` for roles that are not finance or the division owner. Masking is the measure-level control RLS does not provide.
- Orchestrate with a task graph in the same order as `sql/10_staging`, `sql/20_marts`, `sql/30_analytics`. The local runner is that graph without a scheduler.
- Keep the KPI catalog in version control. Generate the dictionary in the same task that builds the views, and fail the task when `rekpi` quality checks fail.

Do not point the agent at `RAW` or at the fact tables. The secure views are the contract. A new question that needs a new cut of the data gets a catalog entry and a view change, not a free-form query.
