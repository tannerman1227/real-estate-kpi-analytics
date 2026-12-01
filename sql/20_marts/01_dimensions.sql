-- Conformed dimensions. Date, entity, and community are shared across divisions.
-- Snowflake: replace generate_series with a date spine
-- (DATEADD + GENERATOR, or a permanent calendar table). Week truncation should
-- pin WEEK_START = 1 so weeks stay Monday-based.

CREATE OR REPLACE TABLE mart.dim_date AS
SELECT
    CAST(STRFTIME(d, '%Y%m%d') AS INTEGER) AS date_key,
    d AS full_date,
    CAST(EXTRACT(YEAR FROM d) AS INTEGER) AS year,
    CAST(EXTRACT(QUARTER FROM d) AS INTEGER) AS quarter,
    CAST(EXTRACT(MONTH FROM d) AS INTEGER) AS month_num,
    STRFTIME(d, '%B') AS month_name,
    STRFTIME(d, '%Y-%m') AS year_month,
    CAST(EXTRACT(DAY FROM d) AS INTEGER) AS day_of_month,
    CAST(DATE_TRUNC('month', d) AS DATE) AS month_start,
    CAST(STRFTIME(CAST(DATE_TRUNC('week', d) AS DATE), '%Y%m%d') AS INTEGER) AS week_start_key
FROM (
    SELECT CAST(gs AS DATE) AS d
    FROM GENERATE_SERIES(DATE '2024-01-01', DATE '2026-12-31', INTERVAL 1 DAY) AS t(gs)
);

CREATE OR REPLACE TABLE mart.dim_entity AS
SELECT
    CAST(ROW_NUMBER() OVER (ORDER BY entity_code) AS INTEGER) AS entity_key,
    entity_code,
    entity_name,
    division
FROM seeds.entity;

CREATE OR REPLACE TABLE mart.dim_community AS
SELECT
    CAST(ROW_NUMBER() OVER (ORDER BY community_code) AS INTEGER) AS community_key,
    c.community_code,
    c.community_name,
    c.entity_code,
    e.entity_key,
    c.metro,
    c.city,
    c.asset_class,
    CAST(c.opening_lots_available AS INTEGER) AS opening_lots_available,
    CAST(c.lot_capacity AS INTEGER) AS lot_capacity,
    CAST(c.unit_count AS INTEGER) AS unit_count
FROM seeds.community c
JOIN mart.dim_entity e
    ON e.entity_code = c.entity_code;

CREATE OR REPLACE TABLE mart.dim_account AS
SELECT
    CAST(ROW_NUMBER() OVER (ORDER BY account_code) AS INTEGER) AS account_key,
    account_code,
    account_name,
    statement_line,
    CAST(sign_for_noi AS INTEGER) AS sign_for_noi,
    consolidation,
    kpi_group
FROM seeds.account;

CREATE OR REPLACE TABLE mart.dim_channel AS
SELECT
    CAST(ROW_NUMBER() OVER (ORDER BY channel_name) AS INTEGER) AS channel_key,
    channel_name
FROM seeds.channel;

CREATE OR REPLACE TABLE mart.dim_plan AS
SELECT
    CAST(ROW_NUMBER() OVER (ORDER BY plan_name) AS INTEGER) AS plan_key,
    plan_name,
    CAST(sqft AS INTEGER) AS sqft,
    CAST(beds AS INTEGER) AS beds
FROM seeds.plan;
