# What the numbers are doing

Synthetic operating history for Mesquite Range Partners, through 2026-11-30. Nothing here is a forecast or a recommendation.

## How to read a rate in this package

Every rate is recomputed from the summed numerator and the summed denominator. An 8-community average of community rates is not the division rate. Backlog is the last month in the window, not the sum of the months.

## Homebuilding

In 2025, homebuilding sales pace was 2.70 net contracts per active community-month, down from 3.91 in 2024.

2025 absorption was 2.7%, compared with 5.4% in 2024. Absorption is net contracts divided by lots offered (beginning inventory plus releases), not an annualized rate and not an average of community rates.

Using beginning inventory rather than lots offered, 2024 net sales covered the starting stock in about 17 months and 2025 sales covered it in about 35 months. Those are sum of beginning-of-month lots divided by net contracts. They are not a prediction that the current lots will take that long to sell, because releases and cancellations keep moving the stock.

The 2025 cancellation rate was 14.0%, compared with 6.0% in 2024. Cancellations are dated in the cancel month, so this is not a cohort fallout rate.

Mission Verde's March through May 2025 cancellation rate was 55.6%, against 14.3% in the other months of 2025 at that community. That is a real cluster in this synthetic file. It does not say why buyers cancelled, and it does not restate the months the contracts were written.

Gross margin per closing was $92,639 in 2025 and $111,039 in 2024, on the operational close date, before overhead, marketing, and interest.

The margin uses contract price after incentives, minus lot cost and build cost, on the close date. It will not match GL account 4100 minus account 5100 in a month with cutoff timing. It says nothing about overhead, land residual, or cash.

Average contract-to-close cycle time was 155.6 days in 2025 and 139.7 days in 2024.

Cycle time here is contract date to close date for homes that closed. Cancelled contracts are out. Homes still in backlog are out. It is not a construction-stage cycle.

Hill Country Reserve offered no lots starting 2026-07-01. A sold-out community drops out of the absorption denominator. If someone averages only the communities that still have lots, the division can look healthier because the sold-out community is missing. The governed rate keeps the community in the history and shows a zero denominator instead of dropping the row quietly.

Backlog value at 30 November 2026 was $62,422,614.

Backlog value is contract price still open at that month end. It is not revenue and not a forecast of the price at closing.

## Living, land, and the GL

Living occupancy in 2025 was 94.4% and delinquency was 2.1% of billed rent.

2025 NOI versus budget was 1.3% after dropping the one property-month whose budget failed the scale rule.

A small favorable NOI variance at entity level is not the same thing as every property making budget. Knox Street Lofts delinquency was 6.8% in August 2025, and NOI that month was -13.0% versus budget. The entity total nets that miss against properties that ran ahead of the smooth budget. April 2025 Knox Street rental budget was stored in thousands in the source file. The scale rule nulled it. That month is out of the variance KPI and still in actual NOI. The variance is therefore not a complete-year budget coverage statement until the reviewer reads the exception.

Domain Yard lease trade-out was -3.0% in the first half of 2026 and 4.5% in the second half. The full-year 2026 rate was 3.6%.

Trade-out mixes new leases and renewals. The full-year number hides the first-half concession. It is not evidence that rents 'were flat all year,' and it is not a market index.

Home-closing revenue recognized in the GL is $397,283,185. Event-dated closing revenue is $398,849,149. The $1,565,964 difference is November 2026 closings on or after the 27th, still in transit.

That bridge is the whole difference between the operational close date and GL 4100 across the file. It is not a mystery plug. Quarantined contracts are in neither side.

Intercompany lot-transfer revenue sits on the land entity in account 4210. Adding it to home closing revenue double counts the lot. Development cost variance against a smooth monthly budget will swing in delivery months even when the project is on its own annual plan. A quiet month is often just a month with no scheduled delivery.

## Anomalies

The screen flagged 136 community-period points. A point is flagged when it is at least 2.5 sample standard deviations from the prior 12 periods of the same series, or outside the 1.5 IQR fences of those periods. The current point is not part of its own history. Series shorter than 8 prior periods are not scored. With eight homebuilding communities and about 150 weeks, a 2.5-sigma screen will mark ordinary noise. Isolated flags are not a finding. Clusters are the ones worth a human look.

Clusters (two or more flags for the same community and KPI within six periods):

- Oak Creek / weekly_sales_pace: 5 flags from 2025-01-27 to 2025-04-14.
- Pine Hollow / weekly_sales_pace: 5 flags from 2026-04-06 to 2026-06-15.
- Westbury Trails / weekly_sales_pace: 5 flags from 2026-05-11 to 2026-08-10.
- Barton Glen / weekly_sales_pace: 4 flags from 2026-01-05 to 2026-03-09.
- Clearfork Crossing / weekly_sales_pace: 4 flags from 2026-01-05 to 2026-02-16.
- Hill Country Reserve / weekly_sales_pace: 4 flags from 2024-10-14 to 2024-12-16.
- Hill Country Reserve / weekly_sales_pace: 4 flags from 2026-02-09 to 2026-03-30.
- Knox Street Lofts / delinquency_rate: 4 flags from 2025-08-01 to 2025-11-01.
- Mesa Ridge / weekly_sales_pace: 4 flags from 2025-03-17 to 2025-05-12.
- Mission Verde / weekly_sales_pace: 4 flags from 2026-03-02 to 2026-04-06.
- Pine Hollow / weekly_sales_pace: 4 flags from 2024-06-17 to 2024-08-12.
- Hill Country Reserve / weekly_sales_pace: 3 flags from 2025-11-03 to 2025-12-01.

A flag does not identify a broken process, a bad actor, or next month's value. Weekly net contracts are small integers, so the fences are jumpy. Delinquency flags on Knox Street from late 2025 line up with the occupancy drop already visible in the rent roll; the flag is a pointer back to that roll, not a second independent fact.

## What this does not mean

- It does not say the 2025 slowdown was caused by rates, price, or product. The generator has those patterns baked in. The warehouse can show where the math moved, not the cause.
- It does not produce a lot-status aging. There is no dirt-versus-complete subledger.
- It does not convert leads at the person level. Lead-to-contract is two independent counts.
- It does not consolidate the three entities into equity value. Intercompany lots are flagged so they can be left out.
- It does not release an alert. Flags and the monthly summary sit in the review queue until a person accepts them.
