# Sample agent answers

Each answer cites the catalog definition and the SQL that produced the number. Denied questions return no figure.

## executive: What was homebuilding absorption in 2025?

Decision: `answered`. Matched the governed catalog.

Absorption Rate for Homebuilding (2025) was 2.7%. Formula: SUM(net_contracts) / SUM(lots_offered). Source: analytics.vw_homebuilding_monthly.

Definition: Net contracts divided by lots offered. Lots offered are lots available at the beginning of the month plus lots released to the sales floor during the month. Cancellations put a lot back only at month end, so a cancelled lot is not available to resell until the next month.

```sql
SELECT
                SUM(net_contracts) AS numerator,
                SUM(lots_offered) AS denominator,
                SUM(net_contracts) * 1.0 / NULLIF(SUM(lots_offered), 0) AS value,
                COUNT(*) AS row_count
            FROM analytics.vw_homebuilding_monthly
            WHERE month_start >= ? AND month_start < ? AND entity_code IN (?)
```

Parameters: 2025-01-01, 2026-01-01, HB

Caveat: Do not multiply a monthly absorption rate by 12 and call it an annual rate without saying so. Do not average community rates. A community that is selling out will show a high rate because the denominator shrinks, even when the number of sales is ordinary. Months with no lots offered are excluded from the denominator only when the sum itself is zero.

## executive: What was gross margin per closing in 2025?

Decision: `answered`. Matched the governed catalog.

Gross Margin per Closing for Homebuilding (2025) was $92,639. Formula: SUM(gross_margin_amount) / SUM(closings). Source: analytics.vw_homebuilding_monthly.

Definition: Sum of (contract price minus lot cost minus build cost) on homes closed in the period, divided by the number of closings. Price is after incentives.

```sql
SELECT
                SUM(gross_margin_amount) AS numerator,
                SUM(closings) AS denominator,
                SUM(gross_margin_amount) * 1.0 / NULLIF(SUM(closings), 0) AS value,
                COUNT(*) AS row_count
            FROM analytics.vw_homebuilding_monthly
            WHERE month_start >= ? AND month_start < ? AND entity_code IN (?)
```

Parameters: 2025-01-01, 2026-01-01, HB

Caveat: This is an operational margin on the closing date, before corporate overhead, marketing, and interest. It will not match GL home margin in a month when closings fall on or after the 27th, because those dollars are recognized in the next GL month. It is not a contribution margin and not cash.

## leasing_manager: What was gross margin per closing in 2025?

Decision: `denied`. The leasing_manager role cannot see Gross Margin per Closing. Multifamily and commercial entity only. No homebuilding margin, backlog, absorption, or sales pace. No figure is returned.

## leasing_manager: What was occupancy in 2025?

Decision: `answered`. Matched the governed catalog.

Occupancy Rate for Living (2025) was 94.4%. Formula: SUM(units_occupied) / SUM(units_total). Source: analytics.vw_leasing_monthly.

Definition: Occupied units divided by total units, summed across property-months in the period. A 240-unit property counts more than a 22-unit retail asset.

```sql
SELECT
                SUM(units_occupied) AS numerator,
                SUM(units_total) AS denominator,
                SUM(units_occupied) * 1.0 / NULLIF(SUM(units_total), 0) AS value,
                COUNT(*) AS row_count
            FROM analytics.vw_leasing_monthly
            WHERE month_start >= ? AND month_start < ? AND entity_code IN (?)
```

Parameters: 2025-01-01, 2026-01-01, MC

Caveat: This is economic unit occupancy at month end, not a square-foot occupancy and not a daily average. Retail shop space is included in the Living entity. It does not measure rent collected.

## finance_partner: What was NOI vs budget in 2025?

Decision: `answered`. Matched the governed catalog.

NOI vs Budget for Living (2025) was 1.3%. Formula: SUM(noi_actual where budget is present) / SUM(noi_budget) - 1. Source: analytics.vw_leasing_monthly. 1 rows with a null budget were excluded from this variance.

Definition: (NOI actual minus NOI budget) divided by NOI budget. Property-months whose budget is null because a component failed the budget scale rule are left out of both the numerator and the denominator.

```sql
SELECT
                SUM(CASE WHEN noi_budget IS NOT NULL THEN noi_actual END) AS numerator,
                SUM(noi_budget) AS denominator,
                (
                    SUM(CASE WHEN noi_budget IS NOT NULL THEN noi_actual END) - SUM(noi_budget)
                ) * 1.0 / NULLIF(SUM(noi_budget), 0) AS value,
                COUNT(*) AS row_count,
                SUM(CASE WHEN noi_budget IS NULL THEN 1 ELSE 0 END) AS incomplete_budget_rows
            FROM analytics.vw_leasing_monthly
            WHERE month_start >= ? AND month_start < ? AND entity_code IN (?)
```

Parameters: 2025-01-01, 2026-01-01, MC

Caveat: A small favorable variance at entity level can hide a property that missed budget. This compares actuals to the GL budget, not to last year. It is not a forecast. Incomplete budget months are excluded and should be read in the data-quality report before someone treats the variance as complete.

## homebuilding_director: What was sales pace in Houston in Q2 2025?

Decision: `answered`. Matched the governed catalog.

Sales Pace for Houston (Q2 2025) was 3.89. Formula: SUM(net_contracts) / SUM(is_active_selling). Source: analytics.vw_homebuilding_monthly.

Definition: Net contracts in the period divided by the number of community-months that had lots offered or at least one gross contract. Net contracts are gross contracts written in the month minus cancellations dated in the month.

```sql
SELECT
                SUM(net_contracts) AS numerator,
                SUM(is_active_selling) AS denominator,
                SUM(net_contracts) * 1.0 / NULLIF(SUM(is_active_selling), 0) AS value,
                COUNT(*) AS row_count
            FROM analytics.vw_homebuilding_monthly
            WHERE month_start >= ? AND month_start < ? AND entity_code IN (?) AND metro = ?
```

Parameters: 2025-04-01, 2025-07-01, HB, Houston

Caveat: A cancellation is counted in the month it is dated, which may be a later month than the contract. Pace can be negative when cancellations exceed new contracts. This is not a sales-per-week figure and it is not weighted by community size.
