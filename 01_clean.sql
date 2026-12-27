-- Cleaning pipeline (DuckDB). Run from the repo root by build.py.
CREATE OR REPLACE TABLE raw AS SELECT * FROM read_csv('data/raw/orders.csv', header=true,
  types={'created_at':'VARCHAR','city':'VARCHAR','promo_code':'VARCHAR'});

-- Issue 1: UTC (legacy_pos, trailing Z) and IST (app) mixed. Convert all to IST.
-- Issue 2: city spellings, case and trailing spaces.
CREATE OR REPLACE TABLE std AS
SELECT * EXCLUDE (city, created_at),
  created_at LIKE '%Z' AS was_utc,
  CAST(replace(replace(created_at,'T',' '),'Z','') AS TIMESTAMP)
    + CASE WHEN created_at LIKE '%Z' THEN INTERVAL 330 MINUTE ELSE INTERVAL 0 MINUTE END AS ts_ist,
  CASE lower(trim(city))
    WHEN 'mumbai' THEN 'Mumbai' WHEN 'bombay' THEN 'Mumbai'
    WHEN 'bengaluru' THEN 'Bengaluru' WHEN 'bangalore' THEN 'Bengaluru' WHEN 'blr' THEN 'Bengaluru'
    WHEN 'gurugram' THEN 'Gurugram' WHEN 'gurgaon' THEN 'Gurugram'
    WHEN 'hyderabad' THEN 'Hyderabad' WHEN 'hyd' THEN 'Hyderabad' END AS city
FROM raw;

-- Issue 3: the same order logged twice. Deduplicate on (order_id, status) AFTER time conversion.
CREATE OR REPLACE TABLE dedup AS
SELECT * FROM std QUALIFY row_number() OVER (PARTITION BY order_id, status ORDER BY was_utc) = 1;

-- Issue 4: test orders (is_test flag, customer C_TEST_QA, GMV = 1).
CREATE OR REPLACE TABLE notest AS SELECT * FROM dedup WHERE NOT is_test;

-- Issue 5: refunds are negative rows with order_id '<original>-R', stamped later.
CREATE OR REPLACE TABLE refunds AS
SELECT regexp_replace(order_id,'-R$','') AS order_id, -sum(gmv) AS refund_gmv
FROM notest WHERE status='REFUNDED' GROUP BY 1;

CREATE OR REPLACE TABLE cost_rider AS SELECT * FROM read_csv('data/raw/cost_rider_by_hour.csv');
CREATE OR REPLACE TABLE stores AS SELECT * FROM read_csv('data/raw/stores.csv');
CREATE OR REPLACE TABLE experiment AS SELECT * FROM read_csv('data/raw/experiment_assignment.csv');
CREATE OR REPLACE TABLE customers AS SELECT * FROM read_csv('data/raw/customers.csv');

-- One row per delivered order, attributed to the ORIGINAL order time.
CREATE OR REPLACE TABLE base AS
SELECT o.order_id, o.customer_id, o.store_id, o.city, o.ts_ist, hour(o.ts_ist) AS hr,
  CAST(o.ts_ist AS DATE) AS dt,
  o.ts_ist >= TIMESTAMP '2026-09-28' AS since_launch,
  CASE WHEN hour(o.ts_ist) < 4 THEN 'night' ELSE 'day' END AS daypart,
  o.gmv, o.discount, o.delivery_fee, o.promo_code,
  o.delivered_minutes <= o.promised_minutes AS on_time,
  coalesce(r.refund_gmv,0) AS refund_gmv,
  CAST(0.22*(o.gmv-o.discount) + o.delivery_fee AS DOUBLE) AS net_revenue,
  c.rider_cost_per_order AS rider_cost, 7.0::DOUBLE AS packaging_cost,
  e.experiment_group
FROM notest o
LEFT JOIN refunds r USING (order_id)
JOIN cost_rider c ON c.hour = hour(o.ts_ist)
LEFT JOIN experiment e USING (customer_id)
WHERE o.status='DELIVERED';

-- Every night-enabled store x every night since launch (empty nights included).
CREATE OR REPLACE TABLE store_nights AS
SELECT s.store_id, s.city, CAST(d.d AS DATE) AS dt, 2300::DOUBLE AS store_cost
FROM stores s, range(TIMESTAMP '2026-09-28', TIMESTAMP '2026-11-23', INTERVAL 1 DAY) d(d)
WHERE s.night_enabled;

CREATE OR REPLACE TABLE orders_clean AS
SELECT b.*,
  CASE WHEN b.since_launch AND b.daypart='night'
       THEN 2300::DOUBLE / count(*) OVER (PARTITION BY b.store_id, b.dt, b.daypart, b.since_launch) ELSE 0 END AS store_cost
FROM base b;
