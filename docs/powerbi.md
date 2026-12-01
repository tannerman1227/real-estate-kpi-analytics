# Power BI project

`powerbi/MesquiteRangeKPI.pbip` is a Power BI project: a TMDL semantic model and a PBIR report. It is not a guide standing in for a model. It is also not a rendered `.pbix`, and it has not been opened in Power BI Desktop. This environment is Linux and has no Desktop install. The mockups in `docs/images/powerbi_executive_mockup.png` and `docs/images/powerbi_variance_mockup.png` were drawn with Python from the same KPI queries the DAX measures implement. They are labeled as mockups.

## What is in the project

- `MesquiteRangeKPI.SemanticModel/definition/` — TMDL. `database.tmdl`, `model.tmdl`, `relationships.tmdl`, one file per table, and one file per row-level security role.
- `MesquiteRangeKPI.Report/definition/` — PBIR. An executive page (KPI cards, net-contract trend, year and division slicers) and a variance page (NOI by property, community table, metro slicer).
- `measures/kpi_measures.dax` — the same DAX expressions, in a single file for review.
- `theme/mesquite.json` — the theme, also registered on the report.
- `data/*.csv` — the star schema the model imports.

## Relationships

Each fact joins to `DimDate` on `date_key`, to `DimEntity` on `entity_key`, and to `DimCommunity` on `community_key`. `FactGlMonth` also joins to `DimAccount`. `FactLeadWeek` joins to `DimChannel`. Filter direction is the default one-to-many from the dimension. Facts are not joined to each other, so a visual that places homebuilding margin next to occupancy is using shared dimensions, not a hidden many-to-many.

`month_start` on the facts is the first of the month. The date table is daily. A year slicer on `DimDate[year]` filters the facts through `date_key`.

## Measures and the catalog

DAX names match the KPI dictionary. Ratios are `DIVIDE(SUM(numerator), SUM(denominator))`, which is the same ratio-of-sums rule as the SQL. Backlog uses the last `month_start` in the filter, not a sum of months:

```dax
VAR LastMonth = MAX(FactHomebuildingMonth[month_start])
RETURN
    CALCULATE(
        SUM(FactHomebuildingMonth[backlog_value_eom]),
        FactHomebuildingMonth[month_start] = LastMonth
    )
```

`NOI vs Budget` uses `noi_actual_in_budget`, which is null when the budget failed the scale rule, so the null budget month drops out of both sides. `Home Revenue vs Budget` and `NOI Actual GL` are written on `FactGlMonth` with account filters (4100, and the NOI sign on 4300/4400/6100). `tests/test_warehouse.py` evaluates those expressions against the exported CSVs and compares them to the catalog SQL for 2025. That is a reconciliation of the DAX logic, not a run inside the Power BI engine.

## Roles

| Role | Row filter |
| --- | --- |
| Executive, FinancePartner | none |
| HomebuildingDirector | `DimEntity[entity_code] = "HB"` |
| LeasingManager | `DimEntity[entity_code] = "MC"` |
| MarketingAnalyst | Homebuilding or Living |

RLS filters rows. It does not hide the margin measure. See `docs/governance.md`.

## Opening it

1. Install a current Power BI Desktop that opens PBIR and TMDL projects.
2. Open `powerbi/MesquiteRangeKPI.pbip`.
3. Set the `DataRoot` parameter to the absolute path of `powerbi/data/`, with a trailing slash. The shipped value is the placeholder `REPLACE_WITH_ABSOLUTE_PATH_TO_powerbi/data/` because the project cannot know the machine path.
4. Refresh. The CSVs are the import source.

The report will not refresh until that parameter is set. That is a real step, not a hidden failure.
