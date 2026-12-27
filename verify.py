"""Independent pandas recomputation of the 12 answers (does not use the SQL)."""
import json, pandas as pd
o = pd.read_csv('data/raw/orders.csv'); e = pd.read_csv('data/raw/experiment_assignment.csv')
utc = o.created_at.str.endswith('Z')
t = pd.to_datetime(o.created_at.str.replace('T',' ').str.rstrip('Z'))
o['t'] = t.where(~utc, t + pd.Timedelta('5h30min'))
o['city'] = o.city.str.strip().str.lower().replace({'bombay':'mumbai','bangalore':'bengaluru','blr':'bengaluru','gurgaon':'gurugram','hyd':'hyderabad'}).str.title()
d = o.drop_duplicates(['order_id','status']); d = d[d.customer_id != 'C_TEST_QA']
ref = d[d.status=='REFUNDED']; ref = pd.Series(-ref.gmv.values, index=ref.order_id.str[:-2])
x = d[d.status=='DELIVERED'].copy(); x['ref'] = x.order_id.map(ref).fillna(0)
print('Q1', len(x))
x = x[x.t >= '2026-09-28'].copy(); x['night'] = x.t.dt.hour < 4
print('Q2', (x.gmv-x.ref).groupby(x.city).sum().sort_values(ascending=False).round(2).to_dict())
print('Q3', round(100*x.night.mean(),4))
print('Q4', x.groupby('night').gmv.mean().round(2).to_dict())
print('Q5', (100*(x.delivered_minutes<=x.promised_minutes).groupby(x.night).mean()).round(2).to_dict())
rider = x.t.dt.hour.map(pd.read_csv('data/raw/cost_rider_by_hour.csv').set_index('hour').rider_cost_per_order)
x['cm'] = 0.22*(x.gmv-x.discount)+x.delivery_fee-rider-7
sc = 16*56*2300; n = x[x.night]
print('Q6 day', round(x[~x.night].cm.mean(),2), 'night', round((n.cm.sum()-sc)/len(n),2))
print('Q7', ((n.groupby('city').cm.sum()-sc/4)/n.groupby('city').size()).round(2).to_dict())
c = n.customer_id.value_counts(); print('Q8', round(100*(c>=2).mean(),2))
print('Q9', (100*x.groupby('night').ref.sum()/x.groupby('night').gmv.sum()).round(4).to_dict())
print('Q10', len(o)-len(o.drop_duplicates(['order_id','status'])), 'Q11', int(utc.sum()))
a = e.experiment_group.value_counts(); m = n.customer_id.map(e.set_index('customer_id').experiment_group).value_counts()
r = m/a; print('Q12', r.round(4).to_dict(), round(100*(r['free_delivery']/r['control']-1),2))
