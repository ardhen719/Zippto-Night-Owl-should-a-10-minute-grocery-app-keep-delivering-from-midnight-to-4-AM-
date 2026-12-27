"""Free-delivery experiment readout. Run after build.py."""
import numpy as np, pandas as pd, statsmodels.formula.api as smf
from scipy import stats
o = pd.read_parquet('data/orders_clean.parquet')
u = pd.read_parquet('data/users.parquet')
post, pre = o[o.since_launch], o[~o.since_launch]
night, day = post[post.daypart == 'night'].copy(), post[post.daypart == 'day'].copy()
for d in (night, day):
    # variable margin: excludes fixed store cost; refunds treated as lost gross margin
    d['vm'] = d.net_revenue - d.rider_cost - d.packaging_cost
store_total = 896 * 2300

def per_user(df, name, col=None):
    g = df.groupby('customer_id')
    return (g.size() if col is None else g[col].sum()).rename(name)

u = u.set_index('customer_id')
for s in [per_user(night,'night_orders'), per_user(night,'night_vm','vm'), per_user(night,'night_gmv','gmv'),
          per_user(day,'day_orders'), per_user(day,'day_vm','vm'), per_user(pre,'pre_orders'), per_user(pre,'pre_gmv','gmv')]:
    u = u.join(s)
u = u.fillna({c: 0 for c in ['night_orders','night_vm','night_gmv','day_orders','day_vm','pre_orders','pre_gmv']})
u['converted'] = (u.night_orders > 0).astype(float)
u['total_vm'] = u.night_vm + u.day_vm
u['tenure'] = (pd.Timestamp('2026-09-28') - pd.to_datetime(u.signup_date)).dt.days
u['T'] = (u.experiment_group == 'free_delivery').astype(int)
T, C = u[u['T'] == 1], u[u['T'] == 0]

bal = [{'covariate': c, 'control': C[c].mean(), 'free_delivery': T[c].mean(),
        'std_diff': (T[c].mean()-C[c].mean())/u[c].std(), 'p_value': stats.ttest_ind(T[c], C[c], equal_var=False).pvalue}
       for c in ['tenure','pre_orders','pre_gmv']]
bal.append({'covariate':'group size (SRM)','control':len(C),'free_delivery':len(T),'p_value':stats.chisquare([len(C),len(T)]).pvalue})
pd.DataFrame(bal).to_csv('outputs/randomisation.csv', index=False)

res = []
def effect(label, col):
    d = T[col].mean() - C[col].mean()
    se = np.sqrt(T[col].var()/len(T) + C[col].var()/len(C))
    adj = smf.ols(f'{col} ~ T + tenure + pre_orders', u).fit(cov_type='HC1')
    res.append(dict(metric=label, control=C[col].mean(), free_delivery=T[col].mean(), diff=d,
        lift_pct=100*d/C[col].mean(), ci_low=d-1.96*se, ci_high=d+1.96*se, p_value=2*stats.norm.sf(abs(d/se)),
        adjusted_diff=adj.params['T'], adj_ci_low=adj.conf_int().loc['T',0], adj_ci_high=adj.conf_int().loc['T',1]))
for l, c in [('Night conversion (any night order)','converted'), ('Night orders per user','night_orders'),
             ('Night GMV per user (Rs)','night_gmv'), ('Night variable margin per user (Rs)','night_vm'),
             ('Day orders per user','day_orders'), ('Total variable margin per user (Rs)','total_vm')]:
    effect(l, c)

# ratio metrics: delta method, clustered by user
def ratio(label, num):
    out = {}
    for name, g in (('c', C), ('t', T)):
        x, y = g[num].values, g.night_orders.values
        r = x.sum()/y.sum()
        out[name] = (r, np.var(x - r*y, ddof=1)/len(g)/y.mean()**2)
    d = out['t'][0]-out['c'][0]; se = np.sqrt(out['t'][1]+out['c'][1])
    res.append(dict(metric=label, control=out['c'][0], free_delivery=out['t'][0], diff=d, lift_pct=100*d/out['c'][0],
                    ci_low=d-1.96*se, ci_high=d+1.96*se, p_value=2*stats.norm.sf(abs(d/se))))
ratio('Night AOV (Rs)', 'night_gmv'); ratio('Night variable margin per order (Rs)', 'night_vm')
pd.DataFrame(res).round(5).to_csv('outputs/experiment_results.csv', index=False)

# novelty: weekly lift
night['week'] = (night.ts_ist - pd.Timestamp('2026-09-28')).dt.days // 7 + 1
wk = night.groupby(['week','experiment_group']).size().unstack()
wk['control_per_user'] = wk.control/len(C); wk['free_per_user'] = wk.free_delivery/len(T)
wk['lift_pct'] = 100*(wk.free_per_user/wk.control_per_user-1)
se = np.sqrt(1/wk.control + 1/wk.free_delivery)  # approximate Poisson SE of log ratio
r = wk.free_per_user/wk.control_per_user
wk['ci_low'] = 100*(r*np.exp(-1.96*se)-1); wk['ci_high'] = 100*(r*np.exp(1.96*se)-1)
wk.round(4).to_csv('outputs/weekly_lift.csv')
pw = night.groupby(['customer_id','week']).size().unstack(fill_value=0).reindex(u.index, fill_value=0)
slope = pw.values @ (np.arange(1,9)-4.5) / 42.0   # per-user linear trend in weekly orders
s1, s0 = slope[u['T'].values==1], slope[u['T'].values==0]
p_trend = stats.ttest_ind(s1, s0, equal_var=False).pvalue
pd.DataFrame([{'trend_in_weekly_effect': s1.mean()-s0.mean(), 'p_value': p_trend}]).to_csv('outputs/novelty_test.csv', index=False)

# policy scenarios: whole-base, 8 weeks, night contribution after store cost
rows = []
for name, g in (('Free delivery for all', T), ('Rs 25 fee for all', C)):
    k = len(u)/len(g)
    rows.append(dict(policy=name, night_orders=g.night_orders.sum()*k, variable_margin=g.night_vm.sum()*k,
                     store_cost=store_total, night_contribution=g.night_vm.sum()*k-store_total))
pd.DataFrame(rows).round(0).to_csv('outputs/policy_scenarios.csv', index=False)

for f in ['randomisation','experiment_results','weekly_lift','novelty_test','policy_scenarios']:
    print('\n', f); print(pd.read_csv(f'outputs/{f}.csv').round(4).to_string(index=False))
