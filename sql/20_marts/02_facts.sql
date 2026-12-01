-- Facts at their published grains.
-- Homebuilding inventory: beginning lots + releases - gross contracts + cancellations.
-- Cancellations return the lot at month end (not available to resell in the same month).
-- Backlog is a stock measured at month end, not a flow.
-- GL cutoff: a closing on day 27 or later is recognized the following month.
--   That rule is duplicated in rekpi/reference.py as GL_CUTOFF_DAY. The bridge
--   view is the control that the two implementations still agree.

CREATE OR REPLACE TABLE mart.fact_homebuilding_month AS
WITH months AS (
    SELECT
        full_date AS month_start,
        LAST_DAY(full_date) AS month_end,
        date_key
    FROM mart.dim_date
    WHERE day_of_month = 1
      AND full_date BETWEEN DATE '2024-01-01' AND DATE '2026-11-01'
),
grid AS (
    SELECT
        c.community_key,
        c.community_code,
        c.entity_key,
        c.opening_lots_available,
        m.month_start,
        m.month_end,
        m.date_key
    FROM mart.dim_community c
    CROSS JOIN months m
    WHERE c.asset_class = 'Single Family'
),
gross AS (
    SELECT community_code, CAST(DATE_TRUNC('month', contract_date) AS DATE) AS month_start, COUNT(*) AS gross_contracts
    FROM staging.contract_accepted
    GROUP BY 1, 2
),
cancels AS (
    SELECT community_code, CAST(DATE_TRUNC('month', cancel_date) AS DATE) AS month_start, COUNT(*) AS cancellations
    FROM staging.contract_accepted
    WHERE cancel_date IS NOT NULL
      AND cancel_date <= DATE '2026-11-30'
    GROUP BY 1, 2
),
closes AS (
    SELECT
        community_code,
        CAST(DATE_TRUNC('month', close_date) AS DATE) AS month_start,
        COUNT(*) AS closings,
        CAST(SUM(contract_price) AS DECIMAL(18, 2)) AS closing_revenue,
        CAST(SUM(lot_cost + build_cost) AS DECIMAL(18, 2)) AS closing_cost,
        CAST(SUM(contract_price - lot_cost - build_cost) AS DECIMAL(18, 2)) AS gross_margin_amount,
        CAST(SUM(close_date - contract_date) AS INTEGER) AS cycle_time_days_sum
    FROM staging.contract_accepted
    WHERE close_date IS NOT NULL
      AND close_date <= DATE '2026-11-30'
    GROUP BY 1, 2
),
starts AS (
    SELECT community_code, CAST(DATE_TRUNC('month', start_date) AS DATE) AS month_start, COUNT(*) AS starts
    FROM staging.contract_accepted
    WHERE start_date IS NOT NULL
      AND start_date <= DATE '2026-11-30'
    GROUP BY 1, 2
),
releases AS (
    SELECT community_code, CAST(DATE_TRUNC('month', release_date) AS DATE) AS month_start, SUM(lots_released) AS lots_released
    FROM staging.lot_release
    GROUP BY 1, 2
),
joined AS (
    SELECT
        g.community_key,
        g.community_code,
        g.entity_key,
        g.date_key,
        g.month_start,
        g.month_end,
        g.opening_lots_available,
        COALESCE(r.lots_released, 0) AS lots_released,
        COALESCE(gr.gross_contracts, 0) AS gross_contracts,
        COALESCE(ca.cancellations, 0) AS cancellations,
        COALESCE(cl.closings, 0) AS closings,
        COALESCE(st.starts, 0) AS starts,
        COALESCE(cl.closing_revenue, 0) AS closing_revenue,
        COALESCE(cl.closing_cost, 0) AS closing_cost,
        COALESCE(cl.gross_margin_amount, 0) AS gross_margin_amount,
        COALESCE(cl.cycle_time_days_sum, 0) AS cycle_time_days_sum
    FROM grid g
    LEFT JOIN releases r ON r.community_code = g.community_code AND r.month_start = g.month_start
    LEFT JOIN gross gr ON gr.community_code = g.community_code AND gr.month_start = g.month_start
    LEFT JOIN cancels ca ON ca.community_code = g.community_code AND ca.month_start = g.month_start
    LEFT JOIN closes cl ON cl.community_code = g.community_code AND cl.month_start = g.month_start
    LEFT JOIN starts st ON st.community_code = g.community_code AND st.month_start = g.month_start
),
running AS (
    SELECT
        j.*,
        SUM(j.lots_released - j.gross_contracts + j.cancellations) OVER (
            PARTITION BY j.community_code
            ORDER BY j.month_start
            ROWS BETWEEN UNBOUNDED PRECEDING AND CURRENT ROW
        ) AS cumulative_change
    FROM joined j
)
SELECT
    r.date_key,
    r.entity_key,
    r.community_key,
    r.month_start,
    CAST(r.opening_lots_available + r.cumulative_change - (r.lots_released - r.gross_contracts + r.cancellations) AS INTEGER) AS lots_available_bom,
    CAST(r.lots_released AS INTEGER) AS lots_released,
    CAST(r.gross_contracts AS INTEGER) AS gross_contracts,
    CAST(r.cancellations AS INTEGER) AS cancellations,
    CAST(r.gross_contracts - r.cancellations AS INTEGER) AS net_contracts,
    CAST(r.closings AS INTEGER) AS closings,
    CAST(r.starts AS INTEGER) AS starts,
    CAST(r.closing_revenue AS DECIMAL(18, 2)) AS closing_revenue,
    CAST(r.closing_cost AS DECIMAL(18, 2)) AS closing_cost,
    CAST(r.gross_margin_amount AS DECIMAL(18, 2)) AS gross_margin_amount,
    CAST(r.cycle_time_days_sum AS INTEGER) AS cycle_time_days_sum,
    CAST(r.opening_lots_available + r.cumulative_change AS INTEGER) AS lots_available_eom,
    CAST(
        r.opening_lots_available + r.cumulative_change
        - (r.lots_released - r.gross_contracts + r.cancellations)
        + r.lots_released AS INTEGER
    ) AS lots_offered,
    (
        SELECT COUNT(*)
        FROM staging.contract_accepted a
        WHERE a.community_code = r.community_code
          AND a.contract_date <= r.month_end
          AND (a.cancel_date IS NULL OR a.cancel_date > r.month_end)
          AND (a.close_date IS NULL OR a.close_date > r.month_end)
    ) AS backlog_homes_eom,
    CAST((
        SELECT COALESCE(SUM(a.contract_price), 0)
        FROM staging.contract_accepted a
        WHERE a.community_code = r.community_code
          AND a.contract_date <= r.month_end
          AND (a.cancel_date IS NULL OR a.cancel_date > r.month_end)
          AND (a.close_date IS NULL OR a.close_date > r.month_end)
    ) AS DECIMAL(18, 2)) AS backlog_value_eom,
    CASE
        WHEN (
            r.opening_lots_available + r.cumulative_change
            - (r.lots_released - r.gross_contracts + r.cancellations)
            + r.lots_released
        ) > 0
          OR r.gross_contracts > 0 THEN 1
        ELSE 0
    END AS is_active_selling
FROM running r;

CREATE OR REPLACE TABLE mart.fact_leasing_month AS
WITH trade AS (
    SELECT
        community_code,
        CAST(DATE_TRUNC('month', event_date) AS DATE) AS month_start,
        COUNT(*) AS tradeout_events,
        CAST(SUM(prior_rent) AS DECIMAL(18, 2)) AS tradeout_prior_rent,
        CAST(SUM(new_rent) AS DECIMAL(18, 2)) AS tradeout_new_rent,
        CAST(SUM(new_rent - prior_rent) AS DECIMAL(18, 2)) AS tradeout_delta
    FROM staging.lease_event
    WHERE prior_rent > 0
    GROUP BY 1, 2
),
budget AS (
    SELECT
        community_code,
        month_start,
        CAST(SUM(CASE WHEN account_code = '4300' THEN amount_budget END) AS DECIMAL(18, 2)) AS rental_budget,
        CAST(SUM(CASE WHEN account_code = '4400' THEN amount_budget END) AS DECIMAL(18, 2)) AS other_budget,
        CAST(SUM(CASE WHEN account_code = '6100' THEN amount_budget END) AS DECIMAL(18, 2)) AS opex_budget,
        SUM(CASE WHEN account_code IN ('4300', '4400', '6100') AND amount_budget IS NULL THEN 1 ELSE 0 END) AS noi_budget_gaps
    FROM staging.gl_budget
    WHERE account_code IN ('4300', '4400', '6100')
    GROUP BY 1, 2
)
SELECT
    d.date_key,
    c.entity_key,
    c.community_key,
    s.month_start,
    s.units_total,
    s.units_occupied,
    s.billed_rent,
    s.other_income,
    s.operating_expense,
    CAST(s.billed_rent + s.other_income - s.operating_expense AS DECIMAL(18, 2)) AS noi_actual,
    CASE
        WHEN COALESCE(b.noi_budget_gaps, 0) > 0 THEN NULL
        ELSE CAST(COALESCE(b.rental_budget, 0) + COALESCE(b.other_budget, 0) - COALESCE(b.opex_budget, 0) AS DECIMAL(18, 2))
    END AS noi_budget,
    COALESCE(del.delinquent_balance, 0) AS delinquent_balance,
    COALESCE(del.delinquent_units, 0) AS delinquent_units,
    COALESCE(t.tradeout_events, 0) AS tradeout_events,
    COALESCE(t.tradeout_prior_rent, 0) AS tradeout_prior_rent,
    COALESCE(t.tradeout_new_rent, 0) AS tradeout_new_rent,
    COALESCE(t.tradeout_delta, 0) AS tradeout_delta
FROM staging.rent_snapshot s
JOIN mart.dim_community c ON c.community_code = s.community_code
JOIN mart.dim_date d ON d.full_date = s.month_start
LEFT JOIN staging.delinquency del
    ON del.community_code = s.community_code AND del.month_start = s.month_start
LEFT JOIN trade t
    ON t.community_code = s.community_code AND t.month_start = s.month_start
LEFT JOIN budget b
    ON b.community_code = s.community_code AND b.month_start = s.month_start;

CREATE OR REPLACE TABLE mart.fact_land_month AS
WITH budget AS (
    SELECT
        community_code,
        month_start,
        CAST(SUM(CASE WHEN account_code = '5210' THEN amount_budget END) AS DECIMAL(18, 2)) AS development_cost_budget,
        CAST(SUM(CASE WHEN account_code = '4210' THEN amount_budget END) AS DECIMAL(18, 2)) AS intercompany_revenue_budget
    FROM staging.gl_budget
    WHERE account_code IN ('5210', '4210')
    GROUP BY 1, 2
)
SELECT
    d.date_key,
    c.entity_key,
    c.community_key,
    l.month_start,
    l.acres_owned,
    l.acres_entitled,
    l.lots_delivered,
    l.lots_transferred,
    l.development_cost,
    b.development_cost_budget,
    l.intercompany_revenue,
    b.intercompany_revenue_budget
FROM staging.land_month l
JOIN mart.dim_community c ON c.community_code = l.community_code
JOIN mart.dim_date d ON d.full_date = l.month_start
LEFT JOIN budget b
    ON b.community_code = l.community_code AND b.month_start = l.month_start;

CREATE OR REPLACE TABLE mart.fact_gl_month AS
SELECT
    d.date_key,
    c.entity_key,
    c.community_key,
    a.account_key,
    COALESCE(act.month_start, bud.month_start) AS month_start,
    act.amount_actual,
    bud.amount_budget,
    bud.amount_received AS amount_budget_received,
    bud.budget_exception
FROM staging.gl_actual act
FULL OUTER JOIN staging.gl_budget bud
    ON act.community_code = bud.community_code
   AND act.account_code = bud.account_code
   AND act.month_start = bud.month_start
JOIN mart.dim_community c
    ON c.community_code = COALESCE(act.community_code, bud.community_code)
JOIN mart.dim_account a
    ON a.account_code = COALESCE(act.account_code, bud.account_code)
JOIN mart.dim_date d
    ON d.full_date = COALESCE(act.month_start, bud.month_start);

CREATE OR REPLACE TABLE mart.fact_lead_week AS
SELECT
    d.date_key,
    c.entity_key,
    c.community_key,
    ch.channel_key,
    l.week_start,
    l.leads,
    l.traffic
FROM staging.lead_week l
JOIN mart.dim_community c ON c.community_code = l.community_code
JOIN mart.dim_channel ch ON ch.channel_name = l.channel
JOIN mart.dim_date d ON d.full_date = l.week_start;

CREATE OR REPLACE TABLE mart.fact_lead_month AS
SELECT
    d.date_key,
    l.entity_key,
    l.community_key,
    CAST(DATE_TRUNC('month', l.week_start) AS DATE) AS month_start,
    SUM(l.leads) AS leads,
    SUM(l.traffic) AS traffic
FROM mart.fact_lead_week l
JOIN mart.dim_date d
    ON d.full_date = CAST(DATE_TRUNC('month', l.week_start) AS DATE)
GROUP BY 1, 2, 3, 4;
