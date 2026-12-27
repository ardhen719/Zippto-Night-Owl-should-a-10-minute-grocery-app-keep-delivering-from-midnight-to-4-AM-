"""Zippto Night Owl dashboard.  Run: streamlit run app.py"""
from pathlib import Path
import pandas as pd, plotly.express as px, streamlit as st
ROOT = Path(__file__).parent

def find(name):
    """Locate a data file anywhere in the repo."""
    hit = next(ROOT.rglob(name), None)
    if hit is None:
        st.error(f'{name} is not in the GitHub repo. Upload it, then reboot the app.')
        st.stop()
    return hit

st.set_page_config(page_title='Zippto Night Owl', layout='wide')
BANDS = ['00-04 Night','04-11 Morning','11-16 Afternoon','16-21 Evening','21-24 Late']

@st.cache_data
def load():
    cols = ['order_id','customer_id','store_id','city','ts_ist','hr','daypart','gmv','discount','delivery_fee','on_time',
            'refund_gmv','net_revenue','rider_cost','packaging_cost','store_cost','experiment_group']
    o = pd.read_parquet(find('orders_clean.parquet'), columns=cols)
    o['band'] = pd.cut(o.hr, [-1,3,10,15,20,23], labels=BANDS).astype(str)
    o['week'] = (o.ts_ist - pd.Timestamp('2026-08-03')).dt.days//7 + 1
    o['margin'] = o.net_revenue - o.rider_cost - o.packaging_cost - o.store_cost
    return o

def summarise(df, by):
    g = df.groupby(by, observed=True)
    t = g.agg(orders=('order_id','size'), gmv=('gmv','sum'), aov=('gmv','mean'),
              margin_per_order=('margin','mean'), on_time_pct=('on_time','mean'), customers=('customer_id','nunique'))
    n = df.groupby([by,'customer_id'], observed=True).size()
    t['repeat_rate_pct'] = 100*(n>=2).groupby(level=0).mean()
    t['on_time_pct'] *= 100
    return t.round(2).reset_index()

o = load()
st.title('Zippto Night Owl: should nights stay open?')
st.caption('Cleaned delivered orders. Times in IST. Weeks 9-16 are after the night launch (28 Sep 2026).')

sb = st.sidebar
sb.header('Filters')
city = sb.multiselect('City', sorted(o.city.unique()), default=sorted(o.city.unique()))
band = sb.multiselect('Hour band', BANDS, default=BANDS)
weeks = sb.slider('Week', 1, 16, (9, 16))
group = sb.multiselect('Experiment group', ['control','free_delivery'], default=['control','free_delivery'])
f = o[o.city.isin(city) & o.band.isin(band) & o.week.between(*weeks) & o.experiment_group.isin(group)]
if f.empty:
    st.warning('No orders match these filters.'); st.stop()

rep = f.groupby('customer_id').size()
k = st.columns(6)
for col, (label, val) in zip(k, [('Orders', f'{len(f):,}'), ('GMV', f'₹{f.gmv.sum()/1e5:,.1f} L'), ('AOV', f'₹{f.gmv.mean():,.1f}'),
        ('Margin / order', f'₹{f.margin.mean():,.2f}'), ('Repeat rate', f'{100*(rep>=2).mean():.1f}%'), ('On time', f'{100*f.on_time.mean():.1f}%')]):
    col.metric(label, val)

tabs = st.tabs(['Trends', 'Drill-down', 'Experiment', 'Decision'])
with tabs[0]:
    metric = st.selectbox('Metric', ['orders','gmv','aov','margin_per_order','on_time_pct','repeat_rate_pct'])
    t = pd.concat([summarise(g, 'week').assign(daypart=d) for d, g in f.groupby('daypart')])
    st.plotly_chart(px.line(t, x='week', y=metric, color='daypart', markers=True), width='stretch')
    st.plotly_chart(px.bar(summarise(f, 'band'), x='band', y='margin_per_order', title='Margin per order by hour band (₹)'), width='stretch')
    if 'repeat_rate_pct' == metric: st.caption('Repeat rate by week = share of customers with 2+ orders within that week.')
with tabs[1]:
    st.write('Pick a city, then a store, to drill down to individual orders.')
    st.dataframe(summarise(f, 'city'), hide_index=True, width='stretch')
    c = st.selectbox('City to open', sorted(f.city.unique()))
    fc = f[f.city==c]
    st.dataframe(summarise(fc, 'store_id'), hide_index=True, width='stretch')
    s = st.selectbox('Store to open', sorted(fc.store_id.unique()))
    fs = fc[fc.store_id==s]
    st.dataframe(summarise(fs, 'band'), hide_index=True, width='stretch')
    st.dataframe(fs.sort_values('ts_ist', ascending=False).head(500)[['order_id','ts_ist','gmv','discount','delivery_fee','margin','on_time','experiment_group']], hide_index=True, width='stretch')
    st.caption('Latest 500 orders. Night store cost is allocated across each store-night\'s orders.')
with tabs[2]:
    st.caption('Fixed 8-week readout on all assigned users; sidebar filters do not apply.')
    st.dataframe(pd.read_csv(find('experiment_results.csv')), hide_index=True)
    w = pd.read_csv(find('weekly_lift.csv'))
    st.plotly_chart(px.line(w, x='week', y='lift_pct', markers=True, title='Night order lift from free delivery (%), by week since launch',
                            error_y=w.ci_high-w.lift_pct, error_y_minus=w.lift_pct-w.ci_low), width='stretch')
    st.subheader('Randomisation check'); st.dataframe(pd.read_csv(find('randomisation.csv')), hide_index=True)
with tabs[3]:
    st.subheader('City break-even if every night order pays ₹25 (8 weeks)')
    st.dataframe(pd.read_csv(find('city_breakeven.csv')), hide_index=True)
    fc = pd.read_csv(find('night_forecast_daily.csv'), parse_dates=['date'])
    st.plotly_chart(px.line(fc, x='date', y='forecast', color='city', title='4-week night order forecast (current policy)'), width='stretch')
    st.subheader('The 12 answers'); st.markdown(find('answers.md').read_text(encoding='utf-8'))
