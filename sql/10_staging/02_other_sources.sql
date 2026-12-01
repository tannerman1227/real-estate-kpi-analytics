-- Conform the non-contract extracts.
-- Rent snapshots are deduped after the community crosswalk so an earlier,
-- wrong occupancy row cannot survive on a different raw code for the same property.
--
-- The budget scale rule nulls a positive budget that is under 2% of the
-- typical (median over $1,000) budget for that community and account, when
-- that typical budget is itself over $10,000. It does not impute a replacement.
-- Snowflake: MEDIAN and CASE are supported. Use TRY_TO_DATE for the date expression.

CREATE OR REPLACE TABLE staging.lot_release AS
SELECT
    TRY_CAST(r.source_row_id AS INTEGER) AS source_row_id,
    c.community_code,
    e.entity_code,
    COALESCE(
        TRY_CAST(NULLIF(TRIM(r.release_date_raw), '') AS DATE),
        CAST(TRY_STRPTIME(NULLIF(TRIM(r.release_date_raw), ''), '%m/%d/%Y') AS DATE),
        CAST(TRY_STRPTIME(NULLIF(TRIM(r.release_date_raw), ''), '%Y%m%d') AS DATE)
    ) AS release_date,
    TRY_CAST(r.lots_released AS INTEGER) AS lots_released
FROM raw.src_lot_release r
LEFT JOIN seeds.community_crosswalk c
    ON UPPER(TRIM(r.community_code_raw)) = UPPER(TRIM(c.source_code))
LEFT JOIN seeds.entity_crosswalk e
    ON UPPER(TRIM(r.entity_code_raw)) = UPPER(TRIM(e.source_code));

CREATE OR REPLACE TABLE staging.rent_snapshot AS
SELECT * EXCLUDE (rn)
FROM (
    SELECT
        typed.*,
        ROW_NUMBER() OVER (
            PARTITION BY community_code, month_start
            ORDER BY extract_ts DESC, source_row_id DESC
        ) AS rn
    FROM (
        SELECT
            TRY_CAST(r.source_row_id AS INTEGER) AS source_row_id,
            r.extract_ts,
            c.community_code,
            e.entity_code,
            COALESCE(
                TRY_CAST(NULLIF(TRIM(r.month_start_raw), '') AS DATE),
                CAST(TRY_STRPTIME(NULLIF(TRIM(r.month_start_raw), ''), '%m/%d/%Y') AS DATE),
                CAST(TRY_STRPTIME(NULLIF(TRIM(r.month_start_raw), ''), '%Y%m%d') AS DATE)
            ) AS month_start,
            TRY_CAST(r.units_total AS INTEGER) AS units_total,
            TRY_CAST(r.units_occupied AS INTEGER) AS units_occupied,
            CAST(TRY_CAST(r.in_place_rent_per_unit AS DECIMAL(18, 2)) AS DECIMAL(18, 2)) AS in_place_rent_per_unit,
            CAST(TRY_CAST(r.billed_rent AS DECIMAL(18, 2)) AS DECIMAL(18, 2)) AS billed_rent,
            CAST(TRY_CAST(r.other_income AS DECIMAL(18, 2)) AS DECIMAL(18, 2)) AS other_income,
            CAST(TRY_CAST(r.operating_expense AS DECIMAL(18, 2)) AS DECIMAL(18, 2)) AS operating_expense
        FROM raw.src_rent_snapshot r
        LEFT JOIN seeds.community_crosswalk c
            ON UPPER(TRIM(r.community_code_raw)) = UPPER(TRIM(c.source_code))
        LEFT JOIN seeds.entity_crosswalk e
            ON UPPER(TRIM(r.entity_code_raw)) = UPPER(TRIM(e.source_code))
    ) typed
) ranked
WHERE rn = 1;

CREATE OR REPLACE TABLE staging.lease_event AS
SELECT
    TRY_CAST(r.source_row_id AS INTEGER) AS source_row_id,
    c.community_code,
    e.entity_code,
    COALESCE(
        TRY_CAST(NULLIF(TRIM(r.event_date_raw), '') AS DATE),
        CAST(TRY_STRPTIME(NULLIF(TRIM(r.event_date_raw), ''), '%m/%d/%Y') AS DATE),
        CAST(TRY_STRPTIME(NULLIF(TRIM(r.event_date_raw), ''), '%Y%m%d') AS DATE)
    ) AS event_date,
    r.event_type,
    CAST(TRY_CAST(r.prior_rent AS DECIMAL(18, 2)) AS DECIMAL(18, 2)) AS prior_rent,
    CAST(TRY_CAST(r.new_rent AS DECIMAL(18, 2)) AS DECIMAL(18, 2)) AS new_rent
FROM raw.src_lease_event r
LEFT JOIN seeds.community_crosswalk c
    ON UPPER(TRIM(r.community_code_raw)) = UPPER(TRIM(c.source_code))
LEFT JOIN seeds.entity_crosswalk e
    ON UPPER(TRIM(r.entity_code_raw)) = UPPER(TRIM(e.source_code));

CREATE OR REPLACE TABLE staging.delinquency AS
SELECT
    c.community_code,
    e.entity_code,
    COALESCE(
        TRY_CAST(NULLIF(TRIM(r.month_start_raw), '') AS DATE),
        CAST(TRY_STRPTIME(NULLIF(TRIM(r.month_start_raw), ''), '%m/%d/%Y') AS DATE),
        CAST(TRY_STRPTIME(NULLIF(TRIM(r.month_start_raw), ''), '%Y%m%d') AS DATE)
    ) AS month_start,
    CAST(TRY_CAST(r.billed_rent AS DECIMAL(18, 2)) AS DECIMAL(18, 2)) AS billed_rent,
    CAST(TRY_CAST(r.delinquent_balance AS DECIMAL(18, 2)) AS DECIMAL(18, 2)) AS delinquent_balance,
    TRY_CAST(r.delinquent_units AS INTEGER) AS delinquent_units
FROM raw.src_delinquency r
LEFT JOIN seeds.community_crosswalk c
    ON UPPER(TRIM(r.community_code_raw)) = UPPER(TRIM(c.source_code))
LEFT JOIN seeds.entity_crosswalk e
    ON UPPER(TRIM(r.entity_code_raw)) = UPPER(TRIM(e.source_code));

CREATE OR REPLACE TABLE staging.lead_week AS
SELECT
    c.community_code,
    e.entity_code,
    COALESCE(
        TRY_CAST(NULLIF(TRIM(r.week_start_raw), '') AS DATE),
        CAST(TRY_STRPTIME(NULLIF(TRIM(r.week_start_raw), ''), '%m/%d/%Y') AS DATE),
        CAST(TRY_STRPTIME(NULLIF(TRIM(r.week_start_raw), ''), '%Y%m%d') AS DATE)
    ) AS week_start,
    r.channel,
    TRY_CAST(r.leads AS INTEGER) AS leads,
    TRY_CAST(r.traffic AS INTEGER) AS traffic
FROM raw.src_lead_week r
LEFT JOIN seeds.community_crosswalk c
    ON UPPER(TRIM(r.community_code_raw)) = UPPER(TRIM(c.source_code))
LEFT JOIN seeds.entity_crosswalk e
    ON UPPER(TRIM(r.entity_code_raw)) = UPPER(TRIM(e.source_code));

CREATE OR REPLACE TABLE staging.land_month AS
SELECT
    c.community_code,
    e.entity_code,
    COALESCE(
        TRY_CAST(NULLIF(TRIM(r.month_start_raw), '') AS DATE),
        CAST(TRY_STRPTIME(NULLIF(TRIM(r.month_start_raw), ''), '%m/%d/%Y') AS DATE),
        CAST(TRY_STRPTIME(NULLIF(TRIM(r.month_start_raw), ''), '%Y%m%d') AS DATE)
    ) AS month_start,
    CAST(TRY_CAST(r.acres_owned AS DECIMAL(18, 2)) AS DECIMAL(18, 2)) AS acres_owned,
    CAST(TRY_CAST(r.acres_entitled AS DECIMAL(18, 2)) AS DECIMAL(18, 2)) AS acres_entitled,
    TRY_CAST(r.lots_delivered AS INTEGER) AS lots_delivered,
    TRY_CAST(r.lots_transferred AS INTEGER) AS lots_transferred,
    CAST(TRY_CAST(r.development_cost AS DECIMAL(18, 2)) AS DECIMAL(18, 2)) AS development_cost,
    CAST(TRY_CAST(r.intercompany_revenue AS DECIMAL(18, 2)) AS DECIMAL(18, 2)) AS intercompany_revenue
FROM raw.src_land_month r
LEFT JOIN seeds.community_crosswalk c
    ON UPPER(TRIM(r.community_code_raw)) = UPPER(TRIM(c.source_code))
LEFT JOIN seeds.entity_crosswalk e
    ON UPPER(TRIM(r.entity_code_raw)) = UPPER(TRIM(e.source_code));

CREATE OR REPLACE TABLE staging.gl_actual AS
SELECT
    c.community_code,
    e.entity_code,
    r.account_code,
    COALESCE(
        TRY_CAST(NULLIF(TRIM(r.month_start_raw), '') AS DATE),
        CAST(TRY_STRPTIME(NULLIF(TRIM(r.month_start_raw), ''), '%m/%d/%Y') AS DATE),
        CAST(TRY_STRPTIME(NULLIF(TRIM(r.month_start_raw), ''), '%Y%m%d') AS DATE)
    ) AS month_start,
    CAST(SUM(TRY_CAST(r.amount AS DECIMAL(18, 2))) AS DECIMAL(18, 2)) AS amount_actual
FROM raw.src_gl_actual r
LEFT JOIN seeds.community_crosswalk c
    ON UPPER(TRIM(r.community_code_raw)) = UPPER(TRIM(c.source_code))
LEFT JOIN seeds.entity_crosswalk e
    ON UPPER(TRIM(r.entity_code_raw)) = UPPER(TRIM(e.source_code))
GROUP BY 1, 2, 3, 4;

CREATE OR REPLACE TABLE staging.gl_budget_typed AS
SELECT
    TRY_CAST(r.source_row_id AS INTEGER) AS source_row_id,
    c.community_code,
    e.entity_code,
    r.account_code,
    COALESCE(
        TRY_CAST(NULLIF(TRIM(r.month_start_raw), '') AS DATE),
        CAST(TRY_STRPTIME(NULLIF(TRIM(r.month_start_raw), ''), '%m/%d/%Y') AS DATE),
        CAST(TRY_STRPTIME(NULLIF(TRIM(r.month_start_raw), ''), '%Y%m%d') AS DATE)
    ) AS month_start,
    CAST(TRY_CAST(r.amount AS DECIMAL(18, 2)) AS DECIMAL(18, 2)) AS amount_received
FROM raw.src_gl_budget r
LEFT JOIN seeds.community_crosswalk c
    ON UPPER(TRIM(r.community_code_raw)) = UPPER(TRIM(c.source_code))
LEFT JOIN seeds.entity_crosswalk e
    ON UPPER(TRIM(r.entity_code_raw)) = UPPER(TRIM(e.source_code));

CREATE OR REPLACE TABLE staging.gl_budget AS
WITH stats AS (
    SELECT
        community_code,
        account_code,
        MEDIAN(CASE WHEN amount_received > 1000 THEN amount_received END) AS median_large
    FROM staging.gl_budget_typed
    GROUP BY 1, 2
)
SELECT
    b.community_code,
    b.entity_code,
    b.account_code,
    b.month_start,
    b.amount_received,
    CASE
        WHEN s.median_large > 10000
         AND b.amount_received > 0
         AND b.amount_received < 0.02 * s.median_large
        THEN NULL
        ELSE b.amount_received
    END AS amount_budget,
    CASE
        WHEN s.median_large > 10000
         AND b.amount_received > 0
         AND b.amount_received < 0.02 * s.median_large
        THEN 'budget_scale'
        ELSE NULL
    END AS budget_exception
FROM staging.gl_budget_typed b
LEFT JOIN stats s
    ON s.community_code = b.community_code
   AND s.account_code = b.account_code;
