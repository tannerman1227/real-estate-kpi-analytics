-- Contract staging.
-- Grain after this file: one row per contract_id in staging.contract_accepted,
-- plus the rejected rows in staging.contract_quarantine.
--
-- Snowflake notes:
--   TRY_STRPTIME(...) is TRY_TO_TIMESTAMP / TRY_TO_DATE with an explicit format.
--   DATE - DATE is the day count on both engines.
--   Dedup uses ROW_NUMBER, which both engines support. QUALIFY can replace the
--   wrapper subquery on Snowflake and DuckDB.

CREATE OR REPLACE TABLE staging.contract_typed AS
SELECT
    TRY_CAST(source_row_id AS INTEGER) AS source_row_id,
    extract_batch_id,
    extract_ts,
    contract_id,
    entity_code_raw,
    community_code_raw,
    lot_number,
    plan_name,
    COALESCE(
        TRY_CAST(NULLIF(TRIM(contract_date_raw), '') AS DATE),
        CAST(TRY_STRPTIME(NULLIF(TRIM(contract_date_raw), ''), '%m/%d/%Y') AS DATE),
        CAST(TRY_STRPTIME(NULLIF(TRIM(contract_date_raw), ''), '%Y%m%d') AS DATE)
    ) AS contract_date,
    COALESCE(
        TRY_CAST(NULLIF(TRIM(start_date_raw), '') AS DATE),
        CAST(TRY_STRPTIME(NULLIF(TRIM(start_date_raw), ''), '%m/%d/%Y') AS DATE),
        CAST(TRY_STRPTIME(NULLIF(TRIM(start_date_raw), ''), '%Y%m%d') AS DATE)
    ) AS start_date,
    COALESCE(
        TRY_CAST(NULLIF(TRIM(cancel_date_raw), '') AS DATE),
        CAST(TRY_STRPTIME(NULLIF(TRIM(cancel_date_raw), ''), '%m/%d/%Y') AS DATE),
        CAST(TRY_STRPTIME(NULLIF(TRIM(cancel_date_raw), ''), '%Y%m%d') AS DATE)
    ) AS cancel_date,
    COALESCE(
        TRY_CAST(NULLIF(TRIM(close_date_raw), '') AS DATE),
        CAST(TRY_STRPTIME(NULLIF(TRIM(close_date_raw), ''), '%m/%d/%Y') AS DATE),
        CAST(TRY_STRPTIME(NULLIF(TRIM(close_date_raw), ''), '%Y%m%d') AS DATE)
    ) AS close_date,
    status_raw,
    CAST(TRY_CAST(base_price AS DECIMAL(18, 2)) AS DECIMAL(18, 2)) AS base_price,
    CAST(TRY_CAST(lot_premium AS DECIMAL(18, 2)) AS DECIMAL(18, 2)) AS lot_premium,
    CAST(ABS(TRY_CAST(incentive_amount AS DECIMAL(18, 2))) AS DECIMAL(18, 2)) AS incentive_amount,
    incentive_convention,
    CAST(TRY_CAST(lot_cost AS DECIMAL(18, 2)) AS DECIMAL(18, 2)) AS lot_cost,
    CAST(TRY_CAST(build_cost AS DECIMAL(18, 2)) AS DECIMAL(18, 2)) AS build_cost,
    salesperson_id,
    lead_id
FROM raw.src_contract;

CREATE OR REPLACE TABLE staging.contract_deduped AS
SELECT * EXCLUDE (rn)
FROM (
    SELECT
        typed.*,
        ROW_NUMBER() OVER (
            PARTITION BY contract_id
            ORDER BY extract_ts DESC, source_row_id DESC
        ) AS rn
    FROM staging.contract_typed typed
) ranked
WHERE rn = 1;

CREATE OR REPLACE TABLE staging.contract_conformed AS
SELECT
    d.source_row_id,
    d.extract_batch_id,
    d.extract_ts,
    d.contract_id,
    d.entity_code_raw,
    d.community_code_raw,
    e.entity_code,
    c.community_code,
    d.lot_number,
    d.plan_name,
    d.contract_date,
    d.start_date,
    d.cancel_date,
    d.close_date,
    d.status_raw,
    s.status_code AS status_text,
    d.base_price,
    d.lot_premium,
    d.incentive_amount,
    CAST(d.base_price + d.lot_premium - d.incentive_amount AS DECIMAL(18, 2)) AS contract_price,
    d.lot_cost,
    d.build_cost,
    d.salesperson_id,
    d.lead_id,
    CASE
        WHEN d.cancel_date IS NOT NULL AND (d.close_date IS NULL OR d.cancel_date <= d.close_date) THEN 'cancelled'
        WHEN d.close_date IS NOT NULL THEN 'closed'
        ELSE 'backlog'
    END AS status_derived,
    CASE
        WHEN c.community_code IS NULL THEN 'unmapped_community'
        WHEN e.entity_code IS NULL THEN 'unmapped_entity'
        WHEN d.contract_date IS NULL THEN 'bad_contract_date'
        WHEN d.cancel_date IS NOT NULL AND d.close_date IS NOT NULL AND d.cancel_date > d.close_date THEN 'cancel_after_close'
        ELSE NULL
    END AS quarantine_reason
FROM staging.contract_deduped d
LEFT JOIN seeds.entity_crosswalk e
    ON UPPER(TRIM(d.entity_code_raw)) = UPPER(TRIM(e.source_code))
LEFT JOIN seeds.community_crosswalk c
    ON UPPER(TRIM(d.community_code_raw)) = UPPER(TRIM(c.source_code))
LEFT JOIN seeds.status_crosswalk s
    ON UPPER(TRIM(d.status_raw)) = UPPER(TRIM(s.source_code));

CREATE OR REPLACE TABLE staging.contract_quarantine AS
SELECT *
FROM staging.contract_conformed
WHERE quarantine_reason IS NOT NULL;

CREATE OR REPLACE TABLE staging.contract_accepted AS
SELECT *
FROM staging.contract_conformed
WHERE quarantine_reason IS NULL;
