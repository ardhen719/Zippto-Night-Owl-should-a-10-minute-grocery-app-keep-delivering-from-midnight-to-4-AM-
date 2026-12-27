"""Run: python build.py  -> cleans data, answers the 12 questions, writes dashboard data."""
import re, duckdb, pandas as pd
con = duckdb.connect()
con.execute(open('sql/01_clean.sql').read())
q = lambda s: con.execute(s).df()

parts = re.split(r'^-- (Q\d+)\n', open('sql/02_questions.sql').read(), flags=re.M)[1:]
with open('outputs/answers.md', 'w') as f:
    f.write('# Answer table\n')
    for name, sql in zip(parts[::2], parts[1::2]):
        res = q(sql)
        cols = list(res.columns)
        table = '\n'.join(['| ' + ' | '.join(cols) + ' |', '|' + '---|' * len(cols)] +
                          ['| ' + ' | '.join(str(v) for v in row) + ' |' for row in res.itertuples(index=False)])
        f.write(f'\n## {name}\n\n{table}\n\n```sql\n{sql.strip()}\n```\n')
        print(name); print(res.to_string(index=False))

# Data-quality log
n = lambda s: con.execute(s).fetchone()[0]
log = [
 ('Raw rows', n('select count(*) from raw'), 'starting point'),
 ('UTC timestamps (legacy_pos)', n('select count(*) from std where was_utc'), '+05:30 to IST'),
 ('Non-standard city text', n("select count(*) from raw r where city not in ('Mumbai','Bengaluru','Gurugram','Hyderabad')"), 'mapped to 4 cities'),
 ('Duplicate rows', n('select count(*) from std') - n('select count(*) from dedup'), 'one row per (order_id, status)'),
 ('Rows after dedup', n('select count(*) from dedup'), ''),
 ('Test rows (after dedup)', n('select count(*) from dedup where is_test'), 'removed'),
 ('Refund rows', n("select count(*) from notest where status='REFUNDED'"), 'linked to original order'),
 ('Cancelled rows', n("select count(*) from notest where status='CANCELLED'"), 'excluded'),
 ('Delivered orders (final)', n('select count(*) from orders_clean'), ''),
]
pd.DataFrame(log, columns=['check', 'rows', 'fix']).to_csv('outputs/data_quality.csv', index=False)
print(pd.DataFrame(log).to_string())

con.execute("COPY orders_clean TO 'data/orders_clean.parquet' (FORMAT parquet, COMPRESSION zstd)")
con.execute("COPY store_nights TO 'data/store_nights.parquet' (FORMAT parquet)")
con.execute("COPY (select customer_id, experiment_group, signup_date from experiment join customers using(customer_id)) TO 'data/users.parquet' (FORMAT parquet)")

band = "CASE WHEN hr<4 THEN '00-04 Night' WHEN hr<11 THEN '04-11 Morning' WHEN hr<16 THEN '11-16 Afternoon' WHEN hr<21 THEN '16-21 Evening' ELSE '21-24 Late' END"
ue = q(f"""with o as (select city, {band} band, count(*) orders, avg(gmv) aov, avg(discount) discount, avg(net_revenue) net_revenue,
  avg(rider_cost) rider, avg(packaging_cost) packaging, sum(store_cost) sc from orders_clean where since_launch group by all),
 s as (select city, sum(store_cost) total from store_nights group by 1)
 select o.city, band, orders, aov, discount, net_revenue, rider, packaging,
   case when band='00-04 Night' then s.total/orders else 0 end as store,
   net_revenue-rider-packaging-case when band='00-04 Night' then s.total/orders else 0 end as margin_per_order
 from o join s using(city) order by city, band""")
ue.round(2).to_csv('outputs/unit_economics.csv', index=False); print(ue.round(2).to_string(index=False))
print(q("""select daypart, avg(gmv) gmv, avg(discount) disc, avg(delivery_fee) fee, avg(net_revenue) rev, avg(rider_cost) rider,
 sum(refund_gmv)/count(*) refund_per_order, count(*) n from orders_clean where since_launch group by 1""").to_string())
print(q("select count(*) store_nights, sum(store_cost) cost, (select count(distinct (store_id,dt)) from orders_clean where since_launch and daypart='night') with_orders from store_nights").to_string())
