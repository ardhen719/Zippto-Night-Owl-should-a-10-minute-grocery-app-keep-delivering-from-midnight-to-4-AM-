-- Q1
SELECT count(*) AS delivered_orders FROM orders_clean;
-- Q2
SELECT city, round(sum(gmv-refund_gmv),2) AS net_gmv, rank() OVER (ORDER BY sum(gmv-refund_gmv) DESC) AS rnk
FROM orders_clean WHERE since_launch GROUP BY city ORDER BY rnk;
-- Q3
SELECT round(100.0*avg((daypart='night')::INT),4) AS night_share_pct FROM orders_clean WHERE since_launch;
-- Q4
SELECT daypart, round(avg(gmv),2) AS aov FROM orders_clean WHERE since_launch GROUP BY daypart ORDER BY daypart;
-- Q5
SELECT daypart, round(100.0*avg(on_time::INT),2) AS on_time_pct FROM orders_clean WHERE since_launch GROUP BY daypart ORDER BY daypart;
-- Q6
WITH o AS (SELECT daypart, count(*) n, sum(net_revenue-rider_cost-packaging_cost) cm FROM orders_clean WHERE since_launch GROUP BY daypart)
SELECT daypart, round((cm - CASE WHEN daypart='night' THEN (SELECT sum(store_cost) FROM store_nights) ELSE 0 END)/n, 2) AS cm_per_order
FROM o ORDER BY daypart;
-- Q7
WITH o AS (SELECT city, count(*) n, sum(net_revenue-rider_cost-packaging_cost) cm FROM orders_clean WHERE since_launch AND daypart='night' GROUP BY city),
s AS (SELECT city, sum(store_cost) sc FROM store_nights GROUP BY city)
SELECT city, round((cm-sc)/n,2) AS cm_per_night_order FROM o JOIN s USING (city) ORDER BY cm_per_night_order;
-- Q8
WITH c AS (SELECT customer_id, count(*) n FROM orders_clean WHERE since_launch AND daypart='night' GROUP BY 1)
SELECT count(*) AS night_customers, count(*) FILTER (n>=2) AS repeaters, round(100.0*count(*) FILTER (n>=2)/count(*),2) AS repeat_pct FROM c;
-- Q9
SELECT daypart, round(100.0*sum(refund_gmv)/sum(gmv),4) AS refund_rate_pct FROM orders_clean WHERE since_launch GROUP BY daypart ORDER BY daypart;
-- Q10
SELECT (SELECT count(*) FROM std) - (SELECT count(*) FROM dedup) AS duplicate_rows_removed;
-- Q11
SELECT count(*) AS utc_raw_rows FROM std WHERE was_utc;
-- Q12
WITH a AS (SELECT experiment_group, count(*) users FROM experiment GROUP BY 1),
n AS (SELECT experiment_group, count(*) orders FROM orders_clean WHERE since_launch AND daypart='night' GROUP BY 1),
x AS (SELECT experiment_group, users, orders, orders*1.0/users AS per_user FROM a JOIN n USING (experiment_group))
SELECT experiment_group, users, orders, round(per_user,4) AS night_orders_per_user,
 round(100*(per_user/(SELECT per_user FROM x WHERE experiment_group='control')-1),2) AS lift_pct
FROM x ORDER BY experiment_group;
