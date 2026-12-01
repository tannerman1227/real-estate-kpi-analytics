# KPI dictionary

Generated from `metrics/kpi_catalog.yml`. Do not edit the numbers or formulas here by hand.

Catalog owner: Finance Data Products. As-of date for this dataset: 2026-11-30.

Rates are ratios of sums. Backlog metrics are the last month in the requested period, not a sum across months.

## Sales Pace

- Id: `sales_pace`
- Division: homebuilding
- Grain: community-month
- Owner: Homebuilding Finance
- Source view: `analytics.vw_homebuilding_monthly`
- Aggregation: `ratio_of_sums`
- Formula: `SUM(net_contracts) / SUM(is_active_selling)`
- Format: number
- Polarity: higher_is_better
- Roles: executive, finance_partner, homebuilding_director, marketing_analyst
- Aliases the agent recognizes: sales pace, pace, net sales pace

Net contracts in the period divided by the number of community-months that had lots offered or at least one gross contract. Net contracts are gross contracts written in the month minus cancellations dated in the month.

Caveats: A cancellation is counted in the month it is dated, which may be a later month than the contract. Pace can be negative when cancellations exceed new contracts. This is not a sales-per-week figure and it is not weighted by community size.

## Absorption Rate

- Id: `absorption_rate`
- Division: homebuilding
- Grain: community-month
- Owner: Homebuilding Finance
- Source view: `analytics.vw_homebuilding_monthly`
- Aggregation: `ratio_of_sums`
- Formula: `SUM(net_contracts) / SUM(lots_offered)`
- Format: percent
- Polarity: higher_is_better
- Roles: executive, finance_partner, homebuilding_director, marketing_analyst
- Aliases the agent recognizes: absorption rate, absorption

Net contracts divided by lots offered. Lots offered are lots available at the beginning of the month plus lots released to the sales floor during the month. Cancellations put a lot back only at month end, so a cancelled lot is not available to resell until the next month.

Caveats: Do not multiply a monthly absorption rate by 12 and call it an annual rate without saying so. Do not average community rates. A community that is selling out will show a high rate because the denominator shrinks, even when the number of sales is ordinary. Months with no lots offered are excluded from the denominator only when the sum itself is zero.

## Cancellation Rate

- Id: `cancellation_rate`
- Division: homebuilding
- Grain: community-month
- Owner: Homebuilding Sales Operations
- Source view: `analytics.vw_homebuilding_monthly`
- Aggregation: `ratio_of_sums`
- Formula: `SUM(cancellations) / SUM(gross_contracts)`
- Format: percent
- Polarity: lower_is_better
- Roles: executive, finance_partner, homebuilding_director, marketing_analyst
- Aliases the agent recognizes: cancellation rate, cancel rate, cancellations rate

Cancellations dated in the period divided by gross contracts written in the period. The numerator and the denominator are not the same cohort.

Caveats: A contract written in March and cancelled in May raises May's rate and does not restate March. A small community can post a 100% rate on one cancellation. This is not a forecast of future fallout.

## Backlog Value

- Id: `backlog_value`
- Division: homebuilding
- Grain: community, month-end stock
- Owner: Homebuilding Finance
- Source view: `analytics.vw_homebuilding_monthly`
- Aggregation: `end_of_period_sum`
- Formula: `SUM(backlog_value_eom) at the last month in the filter`
- Format: currency
- Polarity: context
- Roles: executive, finance_partner, homebuilding_director
- Aliases the agent recognizes: backlog value, backlog dollars, sold not closed

Contract price of homes under contract at the end of the last month in the period. Under contract means the contract date has passed, the home has not closed, and it has not been cancelled as of that month end.

Caveats: Backlog is a stock. Do not sum it across months. Price is the contract price after incentives, not a forecast of the final closing price, and it is not revenue. Revenue is recognized at closing, with the GL cutoff described in the finance bridge.

## Backlog Homes

- Id: `backlog_homes`
- Division: homebuilding
- Grain: community, month-end stock
- Owner: Homebuilding Sales Operations
- Source view: `analytics.vw_homebuilding_monthly`
- Aggregation: `end_of_period_sum`
- Formula: `SUM(backlog_homes_eom) at the last month in the filter`
- Format: integer
- Polarity: context
- Roles: executive, finance_partner, homebuilding_director, marketing_analyst
- Aliases the agent recognizes: backlog homes, backlog units, backlog count

Count of homes in backlog at the end of the last month in the period.

Caveats: A home is not in backlog after its close date or its cancel date. This is not a construction-stage count.

## Gross Margin per Closing

- Id: `gross_margin_per_closing`
- Division: homebuilding
- Grain: closing
- Owner: Homebuilding Finance
- Source view: `analytics.vw_homebuilding_monthly`
- Aggregation: `ratio_of_sums`
- Formula: `SUM(gross_margin_amount) / SUM(closings)`
- Format: currency
- Polarity: higher_is_better
- Roles: executive, finance_partner, homebuilding_director
- Aliases the agent recognizes: gross margin per closing, margin per closing, margin per home, gross margin

Sum of (contract price minus lot cost minus build cost) on homes closed in the period, divided by the number of closings. Price is after incentives.

Caveats: This is an operational margin on the closing date, before corporate overhead, marketing, and interest. It will not match GL home margin in a month when closings fall on or after the 27th, because those dollars are recognized in the next GL month. It is not a contribution margin and not cash.

## Gross Margin Percent

- Id: `gross_margin_pct`
- Division: homebuilding
- Grain: closing
- Owner: Homebuilding Finance
- Source view: `analytics.vw_homebuilding_monthly`
- Aggregation: `ratio_of_sums`
- Formula: `SUM(gross_margin_amount) / SUM(closing_revenue)`
- Format: percent
- Polarity: higher_is_better
- Roles: executive, finance_partner, homebuilding_director
- Aliases the agent recognizes: gross margin percent, margin percent, margin percentage, gross margin %

Operational gross margin dollars divided by closing revenue on homes closed in the period.

Caveats: Same timing and scope limits as gross margin per closing. A mix shift toward lower-priced plans changes the percent even when dollars per home are stable.

## Cycle Time

- Id: `cycle_time_days`
- Division: homebuilding
- Grain: closing
- Owner: Homebuilding Operations
- Source view: `analytics.vw_homebuilding_monthly`
- Aggregation: `ratio_of_sums`
- Formula: `SUM(cycle_time_days_sum) / SUM(closings)`
- Format: number
- Polarity: lower_is_better
- Roles: executive, finance_partner, homebuilding_director
- Aliases the agent recognizes: cycle time, days to close, contract to close

Average days from contract date to close date for homes that closed in the period.

Caveats: Cancelled contracts are excluded because they have no close date. This is not construction cycle time from start to completion, and it is not a cycle time for homes still in backlog.

## Closings

- Id: `closings`
- Division: homebuilding
- Grain: community-month
- Owner: Homebuilding Sales Operations
- Source view: `analytics.vw_homebuilding_monthly`
- Aggregation: `sum`
- Formula: `SUM(closings)`
- Format: integer
- Polarity: higher_is_better
- Roles: executive, finance_partner, homebuilding_director, marketing_analyst
- Aliases the agent recognizes: closings, homes closed, closed homes

Count of homes with a close date in the period, excluding quarantined contracts.

Caveats: Counted on the close date, which can differ from the GL revenue month when the close is on or after the 27th.

## Net Contracts

- Id: `net_contracts`
- Division: homebuilding
- Grain: community-month
- Owner: Homebuilding Sales Operations
- Source view: `analytics.vw_homebuilding_monthly`
- Aggregation: `sum`
- Formula: `SUM(net_contracts)`
- Format: integer
- Polarity: higher_is_better
- Roles: executive, finance_partner, homebuilding_director, marketing_analyst
- Aliases the agent recognizes: net contracts, net sales, net orders

Gross contracts written in the period minus cancellations dated in the period.

Caveats: Not a cohort net of the contracts written in the period. Can be negative.

## Lead to Contract

- Id: `lead_to_contract`
- Division: homebuilding
- Grain: community-month
- Owner: Marketing
- Source view: `analytics.vw_homebuilding_monthly`
- Aggregation: `ratio_of_sums`
- Formula: `SUM(gross_contracts) / SUM(leads)`
- Format: percent
- Polarity: higher_is_better
- Roles: executive, finance_partner, homebuilding_director, marketing_analyst
- Aliases the agent recognizes: lead to contract, lead conversion, conversion rate

Gross contracts divided by marketing leads. Leads are counted in the month of the week-start date. Contracts are not required to join to a person-level lead.

Caveats: This is not a cohort conversion rate and not a unique-person rate. A week that starts in one month and ends in the next is attributed entirely to the week-start month. Traffic spikes from a campaign can lower the rate without any change in sales operations.

## Traffic to Contract

- Id: `traffic_to_contract`
- Division: homebuilding
- Grain: community-month
- Owner: Marketing
- Source view: `analytics.vw_homebuilding_monthly`
- Aggregation: `ratio_of_sums`
- Formula: `SUM(gross_contracts) / SUM(traffic)`
- Format: percent
- Polarity: higher_is_better
- Roles: executive, finance_partner, homebuilding_director, marketing_analyst
- Aliases the agent recognizes: traffic to contract, traffic conversion

Gross contracts divided by onsite and other traffic counts from the marketing extract.

Caveats: Same attribution limits as lead to contract. Traffic is a source-system count, not a verified tour.

## Occupancy Rate

- Id: `occupancy_rate`
- Division: leasing
- Grain: property-month
- Owner: Living Asset Management
- Source view: `analytics.vw_leasing_monthly`
- Aggregation: `ratio_of_sums`
- Formula: `SUM(units_occupied) / SUM(units_total)`
- Format: percent
- Polarity: higher_is_better
- Roles: executive, finance_partner, leasing_manager, marketing_analyst
- Aliases the agent recognizes: occupancy, occupancy rate, occupied

Occupied units divided by total units, summed across property-months in the period. A 240-unit property counts more than a 22-unit retail asset.

Caveats: This is economic unit occupancy at month end, not a square-foot occupancy and not a daily average. Retail shop space is included in the Living entity. It does not measure rent collected.

## Lease Trade-out

- Id: `lease_trade_out`
- Division: leasing
- Grain: lease event
- Owner: Living Asset Management
- Source view: `analytics.vw_leasing_monthly`
- Aggregation: `ratio_of_sums`
- Formula: `SUM(tradeout_delta) / SUM(tradeout_prior_rent)`
- Format: percent
- Polarity: higher_is_better
- Roles: executive, finance_partner, leasing_manager
- Aliases the agent recognizes: lease trade-out, trade-out, tradeout, lease trade out, rent trade-out

Sum of (new rent minus prior rent) divided by sum of prior rent, for new leases and renewals in the period where prior rent is known.

Caveats: This mixes new leases and renewals. It is not a same-tenant renewal spread and not a market-rent index. A full-year rate can hide a concession window in part of the year. Prior rent is the previous rent on the unit, not the asking rent.

## Delinquency Rate

- Id: `delinquency_rate`
- Division: leasing
- Grain: property-month
- Owner: Living Asset Management
- Source view: `analytics.vw_leasing_monthly`
- Aggregation: `ratio_of_sums`
- Formula: `SUM(delinquent_balance) / SUM(billed_rent)`
- Format: percent
- Polarity: lower_is_better
- Roles: executive, finance_partner, leasing_manager
- Aliases the agent recognizes: delinquency, delinquency rate, delinquent

Delinquent receivable balance divided by rent billed in the period.

Caveats: A balance can remain delinquent across months, so this is not new delinquency and it is not a write-off rate. It is not proof of a collections-process failure. Retail and multifamily are pooled when the filter is the whole Living entity.

## NOI

- Id: `noi`
- Division: leasing
- Grain: property-month
- Owner: Living Asset Management
- Source view: `analytics.vw_leasing_monthly`
- Aggregation: `sum`
- Formula: `SUM(noi_actual)`
- Format: currency
- Polarity: higher_is_better
- Roles: executive, finance_partner, leasing_manager
- Aliases the agent recognizes: noi, net operating income

Rental revenue plus other property income minus property operating expense. Marketing (account 6200) and interest (account 7100) are excluded. Intercompany lot transfers are not in NOI.

Caveats: Unlevered property operating result. Not FFO, not cash flow, not contribution after corporate overhead. The April 2025 Knox Street rental budget was rejected by the scale rule; that month's actual NOI is still included here. Variance math is a different KPI and drops incomplete budget months.

## NOI vs Budget

- Id: `noi_variance_pct`
- Division: leasing
- Grain: property-month
- Owner: Living Asset Management
- Source view: `analytics.vw_leasing_monthly`
- Aggregation: `variance_pct`
- Formula: `SUM(noi_actual where budget is present) / SUM(noi_budget) - 1`
- Format: percent
- Polarity: higher_is_better
- Roles: executive, finance_partner, leasing_manager
- Aliases the agent recognizes: noi vs budget, noi variance, noi versus budget

(NOI actual minus NOI budget) divided by NOI budget. Property-months whose budget is null because a component failed the budget scale rule are left out of both the numerator and the denominator.

Caveats: A small favorable variance at entity level can hide a property that missed budget. This compares actuals to the GL budget, not to last year. It is not a forecast. Incomplete budget months are excluded and should be read in the data-quality report before someone treats the variance as complete.

## Home Revenue vs Budget

- Id: `home_revenue_variance_pct`
- Division: homebuilding
- Grain: community-month
- Owner: Homebuilding Finance
- Source view: `analytics.vw_finance_monthly`
- Aggregation: `variance_pct`
- Formula: `SUM(home_revenue_actual) / SUM(home_revenue_budget) - 1, ignoring null budgets`
- Format: percent
- Polarity: higher_is_better
- Roles: executive, finance_partner, homebuilding_director
- Aliases the agent recognizes: home revenue vs budget, closing revenue vs budget, home revenue variance

GL account 4100 actual minus budget, divided by budget. Actuals follow the GL cutoff (closings on day 27 or later move to the next month), not the operational close date.

Caveats: Do not compare this to event-dated closing revenue without the bridge. November 2026 closings on or after the 27th are in transit and are not in the GL actual. Budget is a planning spread, not a seasonally revised forecast.

## Lots Delivered

- Id: `lots_delivered`
- Division: land
- Grain: project-month
- Owner: Land Development
- Source view: `analytics.vw_land_monthly`
- Aggregation: `sum`
- Formula: `SUM(lots_delivered)`
- Format: integer
- Polarity: context
- Roles: executive, finance_partner
- Aliases the agent recognizes: lots delivered, lot deliveries, delivered lots

Lots finished and delivered by the land entity during the period.

Caveats: Not the same thing as lots released to the homebuilding sales floor, and not a monthly tie to homebuilding releases. Deliveries are lumpy by quarter. Do not read a quiet month as a stalled project without checking the delivery calendar.

## Development Cost vs Budget

- Id: `development_cost_variance_pct`
- Division: land
- Grain: project-month
- Owner: Land Development
- Source view: `analytics.vw_land_monthly`
- Aggregation: `variance_pct`
- Formula: `SUM(development_cost) / SUM(development_cost_budget) - 1`
- Format: percent
- Polarity: lower_is_better
- Roles: executive, finance_partner
- Aliases the agent recognizes: development cost vs budget, development cost variance, land cost variance

(Development cost actual minus budget) divided by budget. Negative means under the smooth monthly budget.

Caveats: The budget is spread smoothly. Actual cost follows lot deliveries, so a single quarter can look over budget even when the year is not. This is spend, not an impairment and not NOI.

## Intercompany Lot Revenue

- Id: `intercompany_lot_revenue`
- Division: land
- Grain: project-month
- Owner: Finance Data Products
- Source view: `analytics.vw_land_monthly`
- Aggregation: `sum`
- Formula: `SUM(intercompany_revenue)`
- Format: currency
- Polarity: context
- Roles: executive, finance_partner
- Aliases the agent recognizes: intercompany revenue, intercompany lot revenue, lot transfer revenue

Revenue the land entity records when lots are transferred to the homebuilding entity (GL 4210). The account is flagged intercompany.

Caveats: Eliminate this on a consolidated view. Do not add it to home closing revenue. The homebuilding margin already includes lot cost. Adding the two revenues double counts the lot.
