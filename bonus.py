"""City break-even, day spillover, habit check and 4-week night forecast."""
import numpy as np, pandas as pd, statsmodels.formula.api as smf
o = pd.read_parquet('data/orders_clean.parquet'); u = pd.read_parquet('data/users.parquet')
post = o[o.since_launch]; night = post[post.daypart=='night'].copy()
night['vm'] = night.net_revenue - night.rider_cost - night.packaging_cost

# 1. City break-even if everyone pays Rs 25 (control behaviour scaled to all users)
users = u.experiment_group.value_counts()
c = night[night.experiment_group=='control'].groupby('city').agg(n=('vm','size'), vm=('vm','mean'))
c['orders_per_store_night'] = c.n * len(u)/users['control'] / (4*56)
c['margin_per_order_before_store'] = c.vm
c['breakeven_orders'] = 2300/c.vm
c['profit_per_store_night'] = c.orders_per_store_night*c.vm - 2300
c['profit_8_weeks'] = c.profit_per_store_night*4*56
c[['orders_per_store_night','margin_per_order_before_store','breakeven_orders','profit_per_store_night','profit_8_weeks']].round(1).to_csv('outputs/city_breakeven.csv')

# 2. Do night users order more in the day? Difference-in-differences vs non-night users
day = o[o.daypart=='day']
g = day.groupby(['customer_id','since_launch']).size().unstack(fill_value=0).reindex(u.customer_id, fill_value=0).rename(columns={False:'pre', True:'post'})
g['night_user'] = g.index.isin(night.customer_id).astype(int); g['change'] = g['post']-g['pre']
m = smf.ols('change ~ night_user', g).fit(cov_type='HC1')
t = g.groupby('night_user')[['pre','post']].mean(); t.columns = ['day_orders_before','day_orders_after']
t.round(3).to_csv('outputs/day_spillover.csv')
pd.DataFrame([{'did_estimate': m.params.night_user, 'ci_low': m.conf_int().loc['night_user',0],
  'ci_high': m.conf_int().loc['night_user',1], 'p_value': m.pvalues.night_user}]).round(4).to_csv('outputs/day_spillover_did.csv', index=False)

# 3. Habit: weekly active night customers and first-week cohort return
night['week'] = (night.ts_ist - pd.Timestamp('2026-09-28')).dt.days//7 + 1
w = night.groupby('week').agg(night_orders=('order_id','size'), active_night_customers=('customer_id','nunique'))
first = set(night[night.week==1].customer_id)
w['week1_cohort_active_pct'] = [100*len(first & set(night[night.week==k].customer_id))/len(first) for k in w.index]
w.round(2).to_csv('outputs/habit.csv')

# 4. Forecast: city level (mean of last 14 days) x weekday factor; backtest on last 14 days
d = night.groupby(['city', night.ts_ist.dt.normalize().rename('date')]).size().rename('orders').reset_index()
def forecast(train, dates):
    out = []
    for city, x in train.groupby('city'):
        wd = x.groupby(x.date.dt.dayofweek).orders.mean()/x.orders.mean()
        level = x.sort_values('date').orders.tail(14).mean()
        out.append(pd.DataFrame({'city':city, 'date':dates, 'forecast':level*wd.reindex(dates.dayofweek).values}))
    return pd.concat(out)
cut = d.date.max() - pd.Timedelta(days=13)
test = d[d.date>=cut]
bt = test.merge(forecast(d[d.date<cut], pd.DatetimeIndex(sorted(test.date.unique()))), on=['city','date'])
mape = 100*(abs(bt.forecast-bt.orders)/bt.orders).mean()
pd.DataFrame([{'backtest_days':14, 'city_day_mape_pct':round(mape,1)}]).to_csv('outputs/forecast_backtest.csv', index=False)
f = forecast(d, pd.date_range(d.date.max()+pd.Timedelta(days=1), periods=28))
f.round(1).to_csv('outputs/night_forecast_daily.csv', index=False)
f['week'] = (f.date - f.date.min()).dt.days//7 + 1
f.pivot_table(index='week', columns='city', values='forecast', aggfunc='sum').round(0).to_csv('outputs/night_forecast_weekly.csv')

for n in ['city_breakeven','day_spillover','day_spillover_did','habit','forecast_backtest','night_forecast_weekly']:
    print('\n',n); print(pd.read_csv(f'outputs/{n}.csv').to_string(index=False))
