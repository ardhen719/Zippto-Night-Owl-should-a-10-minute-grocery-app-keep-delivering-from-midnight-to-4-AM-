# Answer table

## Q1

| delivered_orders |
|---|
| 316981 |

```sql
SELECT count(*) AS delivered_orders FROM orders_clean;
```

## Q2

| city | net_gmv | rnk |
|---|---|---|
| Bengaluru | 32123771.74 | 1 |
| Mumbai | 29164027.49 | 2 |
| Gurugram | 17017372.66 | 3 |
| Hyderabad | 16815852.52 | 4 |

```sql
SELECT city, round(sum(gmv-refund_gmv),2) AS net_gmv, rank() OVER (ORDER BY sum(gmv-refund_gmv) DESC) AS rnk
FROM orders_clean WHERE since_launch GROUP BY city ORDER BY rnk;
```

## Q3

| night_share_pct |
|---|
| 16.8904 |

```sql
SELECT round(100.0*avg((daypart='night')::INT),4) AS night_share_pct FROM orders_clean WHERE since_launch;
```

## Q4

| daypart | aov |
|---|---|
| day | 575.3 |
| night | 475.08 |

```sql
SELECT daypart, round(avg(gmv),2) AS aov FROM orders_clean WHERE since_launch GROUP BY daypart ORDER BY daypart;
```

## Q5

| daypart | on_time_pct |
|---|---|
| day | 66.58 |
| night | 80.31 |

```sql
SELECT daypart, round(100.0*avg(on_time::INT),2) AS on_time_pct FROM orders_clean WHERE since_launch GROUP BY daypart ORDER BY daypart;
```

## Q6

| daypart | cm_per_order |
|---|---|
| day | 97.17 |
| night | -21.52 |

```sql
WITH o AS (SELECT daypart, count(*) n, sum(net_revenue-rider_cost-packaging_cost) cm FROM orders_clean WHERE since_launch GROUP BY daypart)
SELECT daypart, round((cm - CASE WHEN daypart='night' THEN (SELECT sum(store_cost) FROM store_nights) ELSE 0 END)/n, 2) AS cm_per_order
FROM o ORDER BY daypart;
```

## Q7

| city | cm_per_night_order |
|---|---|
| Hyderabad | -52.14 |
| Gurugram | -50.65 |
| Mumbai | -9.41 |
| Bengaluru | -1.77 |

```sql
WITH o AS (SELECT city, count(*) n, sum(net_revenue-rider_cost-packaging_cost) cm FROM orders_clean WHERE since_launch AND daypart='night' GROUP BY city),
s AS (SELECT city, sum(store_cost) sc FROM store_nights GROUP BY city)
SELECT city, round((cm-sc)/n,2) AS cm_per_night_order FROM o JOIN s USING (city) ORDER BY cm_per_night_order;
```

## Q8

| night_customers | repeaters | repeat_pct |
|---|---|---|
| 8968 | 7687 | 85.72 |

```sql
WITH c AS (SELECT customer_id, count(*) n FROM orders_clean WHERE since_launch AND daypart='night' GROUP BY 1)
SELECT count(*) AS night_customers, count(*) FILTER (n>=2) AS repeaters, round(100.0*count(*) FILTER (n>=2)/count(*),2) AS repeat_pct FROM c;
```

## Q9

| daypart | refund_rate_pct |
|---|---|
| day | 1.8104 |
| night | 2.7188 |

```sql
SELECT daypart, round(100.0*sum(refund_gmv)/sum(gmv),4) AS refund_rate_pct FROM orders_clean WHERE since_launch GROUP BY daypart ORDER BY daypart;
```

## Q10

| duplicate_rows_removed |
|---|
| 3702 |

```sql
SELECT (SELECT count(*) FROM std) - (SELECT count(*) FROM dedup) AS duplicate_rows_removed;
```

## Q11

| utc_raw_rows |
|---|
| 102224 |

```sql
SELECT count(*) AS utc_raw_rows FROM std WHERE was_utc;
```

## Q12

| experiment_group | users | orders | night_orders_per_user | lift_pct |
|---|---|---|---|---|
| control | 20902 | 13589 | 0.6501 | 0.0 |
| free_delivery | 21098 | 15754 | 0.7467 | 14.85 |

```sql
WITH a AS (SELECT experiment_group, count(*) users FROM experiment GROUP BY 1),
n AS (SELECT experiment_group, count(*) orders FROM orders_clean WHERE since_launch AND daypart='night' GROUP BY 1),
x AS (SELECT experiment_group, users, orders, orders*1.0/users AS per_user FROM a JOIN n USING (experiment_group))
SELECT experiment_group, users, orders, round(per_user,4) AS night_orders_per_user,
 round(100*(per_user/(SELECT per_user FROM x WHERE experiment_group='control')-1),2) AS lift_pct
FROM x ORDER BY experiment_group;
```
