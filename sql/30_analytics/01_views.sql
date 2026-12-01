-- Approved consumption views. The governed agent is allowed to read these
-- views and no other relation. Grains stay explicit so a rate is recomputed
-- from sums rather than averaged.

CREATE OR REPLACE VIEW analytics.vw_homebuilding_monthly AS
SELECT
    e.entity_code,
    e.entity_name,
    c.community_code,
    c.community_name,
    c.metro,
    c.city,
    c.asset_class,
    d.full_date AS month_start,
    d.year,
    d.quarter,
    d.year_month,
    f.lots_available_bom,
    f.lots_released,
    f.lots_offered,
    f.gross_contracts,
    f.cancellations,
    f.net_contracts,
    f.closings,
    f.starts,
    f.closing_revenue,
    f.closing_cost,
    f.gross_margin_amount,
    f.cycle_time_days_sum,
    f.backlog_homes_eom,
    f.backlog_value_eom,
    f.is_active_selling,
    COALESCE(l.leads, 0) AS leads,
    COALESCE(l.traffic, 0) AS traffic
FROM mart.fact_homebuilding_month f
JOIN mart.dim_community c ON c.community_key = f.community_key
JOIN mart.dim_entity e ON e.entity_key = f.entity_key
JOIN mart.dim_date d ON d.date_key = f.date_key
LEFT JOIN mart.fact_lead_month l
    ON l.community_key = f.community_key
   AND l.month_start = f.month_start;

CREATE OR REPLACE VIEW analytics.vw_leasing_monthly AS
SELECT
    e.entity_code,
    e.entity_name,
    c.community_code,
    c.community_name,
    c.metro,
    c.city,
    c.asset_class,
    d.full_date AS month_start,
    d.year,
    d.quarter,
    d.year_month,
    f.units_total,
    f.units_occupied,
    f.billed_rent,
    f.other_income,
    f.operating_expense,
    f.noi_actual,
    f.noi_budget,
    f.delinquent_balance,
    f.delinquent_units,
    f.tradeout_events,
    f.tradeout_prior_rent,
    f.tradeout_new_rent,
    f.tradeout_delta
FROM mart.fact_leasing_month f
JOIN mart.dim_community c ON c.community_key = f.community_key
JOIN mart.dim_entity e ON e.entity_key = f.entity_key
JOIN mart.dim_date d ON d.date_key = f.date_key;

CREATE OR REPLACE VIEW analytics.vw_land_monthly AS
SELECT
    e.entity_code,
    e.entity_name,
    c.community_code,
    c.community_name,
    c.metro,
    c.city,
    d.full_date AS month_start,
    d.year,
    d.quarter,
    d.year_month,
    f.acres_owned,
    f.acres_entitled,
    f.lots_delivered,
    f.lots_transferred,
    f.development_cost,
    f.development_cost_budget,
    f.intercompany_revenue,
    f.intercompany_revenue_budget
FROM mart.fact_land_month f
JOIN mart.dim_community c ON c.community_key = f.community_key
JOIN mart.dim_entity e ON e.entity_key = f.entity_key
JOIN mart.dim_date d ON d.date_key = f.date_key;

CREATE OR REPLACE VIEW analytics.vw_gl_monthly AS
SELECT
    e.entity_code,
    e.entity_name,
    c.community_code,
    c.community_name,
    c.metro,
    c.asset_class,
    a.account_code,
    a.account_name,
    a.statement_line,
    a.sign_for_noi,
    a.consolidation,
    a.kpi_group,
    d.full_date AS month_start,
    d.year,
    d.quarter,
    d.year_month,
    f.amount_actual,
    f.amount_budget,
    f.amount_budget_received,
    f.budget_exception
FROM mart.fact_gl_month f
JOIN mart.dim_community c ON c.community_key = f.community_key
JOIN mart.dim_entity e ON e.entity_key = f.entity_key
JOIN mart.dim_account a ON a.account_key = f.account_key
JOIN mart.dim_date d ON d.date_key = f.date_key;

-- Home closing revenue on the GL calendar, for variance against the GL budget.
-- This is not the same number as event-dated closing_revenue in the
-- homebuilding view when closings fall on or after the cutoff day.
CREATE OR REPLACE VIEW analytics.vw_finance_monthly AS
SELECT
    entity_code,
    community_code,
    community_name,
    metro,
    asset_class,
    month_start,
    year,
    quarter,
    year_month,
    SUM(CASE WHEN account_code = '4100' THEN amount_actual ELSE 0 END) AS home_revenue_actual,
    SUM(CASE WHEN account_code = '4100' THEN amount_budget ELSE 0 END) AS home_revenue_budget,
    SUM(CASE WHEN account_code = '5100' THEN amount_actual ELSE 0 END) AS home_cogs_actual,
    SUM(CASE WHEN account_code = '5100' THEN amount_budget ELSE 0 END) AS home_cogs_budget,
    SUM(CASE WHEN sign_for_noi <> 0 THEN sign_for_noi * COALESCE(amount_actual, 0) ELSE 0 END) AS noi_actual,
    SUM(CASE WHEN sign_for_noi <> 0 THEN sign_for_noi * amount_budget ELSE 0 END) AS noi_budget_component,
    SUM(CASE WHEN sign_for_noi <> 0 AND amount_budget IS NULL AND amount_actual IS NOT NULL THEN 1 ELSE 0 END) AS noi_budget_gaps,
    SUM(CASE WHEN account_code = '4210' THEN amount_actual ELSE 0 END) AS intercompany_revenue,
    SUM(CASE WHEN account_code = '5210' THEN amount_actual ELSE 0 END) AS development_cost_actual,
    SUM(CASE WHEN account_code = '5210' THEN amount_budget ELSE 0 END) AS development_cost_budget,
    SUM(CASE WHEN consolidation = 'intercompany' THEN amount_actual ELSE 0 END) AS intercompany_actual
FROM analytics.vw_gl_monthly
GROUP BY 1, 2, 3, 4, 5, 6, 7, 8, 9;

CREATE OR REPLACE VIEW analytics.vw_home_gl_bridge AS
WITH events AS (
    SELECT
        CAST(DATE_TRUNC('month', close_date) AS DATE) AS month_start,
        CAST(SUM(contract_price) AS DECIMAL(18, 2)) AS event_revenue,
        CAST(SUM(lot_cost + build_cost) AS DECIMAL(18, 2)) AS event_cost,
        CAST(SUM(CASE WHEN EXTRACT(DAY FROM close_date) >= 27 THEN contract_price ELSE 0 END) AS DECIMAL(18, 2)) AS shifted_out_revenue,
        CAST(SUM(CASE WHEN EXTRACT(DAY FROM close_date) >= 27 THEN lot_cost + build_cost ELSE 0 END) AS DECIMAL(18, 2)) AS shifted_out_cost
    FROM staging.contract_accepted
    WHERE close_date IS NOT NULL
      AND close_date <= DATE '2026-11-30'
    GROUP BY 1
),
gl AS (
    SELECT
        month_start,
        CAST(SUM(CASE WHEN account_code = '4100' THEN amount_actual ELSE 0 END) AS DECIMAL(18, 2)) AS gl_revenue,
        CAST(SUM(CASE WHEN account_code = '5100' THEN amount_actual ELSE 0 END) AS DECIMAL(18, 2)) AS gl_cost
    FROM analytics.vw_gl_monthly
    WHERE account_code IN ('4100', '5100')
    GROUP BY 1
)
SELECT
    m.full_date AS month_start,
    COALESCE(e.event_revenue, 0) AS event_revenue,
    COALESCE(e.event_cost, 0) AS event_cost,
    COALESCE(e.shifted_out_revenue, 0) AS shifted_out_revenue,
    COALESCE(e.shifted_out_cost, 0) AS shifted_out_cost,
    COALESCE(prev.shifted_out_revenue, 0) AS shifted_in_revenue,
    COALESCE(prev.shifted_out_cost, 0) AS shifted_in_cost,
    CASE WHEN EXTRACT(MONTH FROM m.full_date) = 11 AND EXTRACT(YEAR FROM m.full_date) = 2026
         THEN COALESCE(e.shifted_out_revenue, 0) ELSE 0 END AS in_transit_revenue,
    CASE WHEN EXTRACT(MONTH FROM m.full_date) = 11 AND EXTRACT(YEAR FROM m.full_date) = 2026
         THEN COALESCE(e.shifted_out_cost, 0) ELSE 0 END AS in_transit_cost,
    COALESCE(g.gl_revenue, 0) AS gl_revenue,
    COALESCE(g.gl_cost, 0) AS gl_cost
FROM mart.dim_date m
LEFT JOIN events e ON e.month_start = m.full_date
LEFT JOIN events prev ON prev.month_start = CAST(m.full_date - INTERVAL 1 MONTH AS DATE)
LEFT JOIN gl g ON g.month_start = m.full_date
WHERE m.day_of_month = 1
  AND m.full_date BETWEEN DATE '2024-01-01' AND DATE '2026-11-01';
