"""Builds report/REPORT.pdf and report/CFO_MEMO.pdf. Run from repo root."""
import re, pandas as pd, matplotlib; matplotlib.use('Agg'); import matplotlib.pyplot as plt
from reportlab.platypus import *
from reportlab.lib.styles import getSampleStyleSheet
from reportlab.lib import colors
from reportlab.lib.pagesizes import A4
S = getSampleStyleSheet()
for s in ('BodyText','Bullet'): S[s].fontSize = 10; S[s].leading = 13
H = lambda s, l=2: Paragraph(s, S[f'Heading{l}'])
P = lambda s: Paragraph(s, S['BodyText'])
B = lambda items: [Paragraph(i, S['Bullet'], bulletText='•') for i in items]
def T(rows, widths=None, size=8):
    st = S['BodyText'].clone('c', fontSize=size, leading=size+2)
    t = Table([[Paragraph(str(c), st) for c in r] for r in rows], colWidths=widths, repeatRows=1)
    t.setStyle(TableStyle([('GRID',(0,0),(-1,-1),.4,colors.grey),('BACKGROUND',(0,0),(-1,0),colors.HexColor('#dfe8f3')),('VALIGN',(0,0),(-1,-1),'TOP')]))
    return t
csv = lambda n: pd.read_csv(f'outputs/{n}.csv')
def build(path, story):
    SimpleDocTemplate(path, pagesize=A4, leftMargin=45, rightMargin=45, topMargin=36, bottomMargin=36).build(story)

# ---------- CFO memo ----------
memo = [H('To: CFO, Zippto | Night delivery (00:00-04:00)', 1),
 H('Decision'),
 P('<b>Do not keep nights as they run today. End free delivery now, charge Rs 25, and keep nights only on a 4-week probation:</b> '
   'Bengaluru and Mumbai with current stores; Gurugram and Hyderabad cut from 4 night stores to 2 each, closing them if the targets below are missed.'),
 H('Three pieces of evidence'),
 *B(['<b>Nights lose money.</b> Margin is Rs -21.52 per night order against Rs +97.17 by day: about Rs 6.3 lakh lost in 8 weeks. Each night order earns Rs 48.71 after rider and packaging, but carries Rs 70 of night store cost.',
     '<b>Free delivery buys little and the effect faded.</b> Night orders per user rose 14.9% (95% CI about 10% to 20% on the absolute difference), with no significant change in how many users ordered at night. The weekly lift fell from +37% to 0% by week 8, while night margin per user fell 31%.',
     '<b>Losses are mostly store density.</b> With a Rs 25 fee a store needs about 37 orders a night. Bengaluru has about 42 (profitable), Mumbai 37 (break-even), Gurugram and Hyderabad about 21 (each loses over Rs 2 lakh per 8 weeks).']),
 H('What the plan is worth (per 8 weeks, night contribution)'),
 T([['Option','Rs lakh'],['Today (half of users free)','-6.3'],['Rs 25 for all, same stores','-3.7'],['Rs 25, Gurugram and Hyderabad nights closed','+0.6'],['Recommended: Rs 25, 2 stores each in Gurugram and Hyderabad, all demand kept','+1.5']], [380,80], 9),
 H('Probation targets (check after 4 weeks)'),
 *B(['At least 37 orders per store-night in every city, or 47 if refunds are charged fully against nights.',
     'Gurugram and Hyderabad keep at least 88% of night orders after consolidation, with on-time % not falling.']),
 H('Risks'),
 *B(['<b>Refunds.</b> The cost sheet excludes them. Deducting the full refunded amount (Rs 12.9 per night order) makes every city loss-making at Rs 25.',
     '<b>Removing a perk</b> may hurt more than never offering it. The test did not measure withdrawal.',
     '<b>Consolidation is untested:</b> longer rides can raise rider cost, delay orders and lose customers.',
     '<b>Habit.</b> 85.7% of night customers ordered again, but only about a third of week-1 night users order at night in any given later week. Daytime ordering showed no significant gain.'])]
build('report/CFO_MEMO.pdf', memo)

# ---------- charts ----------
w = csv('weekly_lift')
plt.figure(figsize=(7,2.8)); plt.errorbar(w.week, w.lift_pct, yerr=[w.lift_pct-w.ci_low, w.ci_high-w.lift_pct], marker='o', capsize=3)
plt.axhline(0, color='grey', lw=.8); plt.title('Night order lift from free delivery (%), by week'); plt.xlabel('Week since launch'); plt.tight_layout(); plt.savefig('report/weekly_lift.png', dpi=160)

# ---------- full report ----------
dq = csv('data_quality').fillna('')
ue = csv('unit_economics'); er = csv('experiment_results')
fmt = lambda v: '-' if pd.isna(v) else f'{v:,.3f}'
answers = [('1 Delivered orders (16 weeks)','316,981'),
 ('2 Net GMV since launch, ranked (Rs)','1. Bengaluru 32,123,771.74; 2. Mumbai 29,164,027.49; 3. Gurugram 17,017,372.66; 4. Hyderabad 16,815,852.52'),
 ('3 Night share of orders','16.89%'),('4 AOV night / day','Rs 475.08 / Rs 575.30'),('5 On-time night / day','80.31% / 66.58%'),
 ('6 Margin per order night / day','Rs -21.52 / Rs 97.17'),('7 Most negative city per night order','Hyderabad (Rs -52.14)'),
 ('8 Night repeat rate','85.72% (7,687 of 8,968)'),('9 Refund rate night / day','2.72% / 1.81%'),
 ('10 Duplicate rows removed','3,702'),('11 Raw rows in UTC','102,224'),('12 Night orders per user, free / control; lift','0.7467 / 0.6501; +14.85%')]
story = [H('Zippto Night Owl: report',1), P('Night = 00:00-04:00 IST. Since launch = from 28 Sep 2026. Delivered, cleaned orders.'),
 H('1. Data quality'), T([['Check','Rows','Fix']]+dq.values.tolist(), [170,60,275]),
 P('Row bridge: 340,249 raw - 3,702 duplicates - 900 test - 10,005 refund rows - 8,661 cancelled = 316,981 delivered. '
   'Duplicates were matched on (order_id, status) after converting to IST, because copies differ in time zone and city spelling. '
   'Refund rows carry order_id + "-R" and are stamped 6 hours later, so each is assigned to the original order\'s time.'),
 H('2. The 12 answers'), T([['Question','Answer']]+answers, [200,305]), P('Queries are in the appendix.'),
 H('3. Unit economics'),
 P('Net revenue = 22% x (GMV - discount) + delivery fee. Margin = net revenue - rider cost (by hour) - Rs 7 packaging - night store cost. '
   'Store cost is Rs 2,300 x 16 stores x 56 nights = Rs 20,60,800. Night orders are not margin-positive overall or in any city.'),
 T([list(ue.columns)]+ue.values.tolist(), [58,80]+[45]*8, 7),
 P('Refund sensitivity: deducting the full refunded GMV changes margin per order to about Rs -34.4 (night) and Rs 86.8 (day).'),
 H('4. Experiment readout'), H('Randomisation',3),
 P('Group sizes, pre-launch order count and pre-launch spend are balanced. Account age differs by 3 days (p = 0.009, standardised difference 0.026). '
   'The difference is tiny, and adjusting for account age and pre-launch orders leaves the results unchanged.'),
 T([['Metric','Control','Free','Diff','95% CI','p','Adjusted diff']]+[[r.metric,fmt(r.control),fmt(r.free_delivery),fmt(r['diff']),f'{r.ci_low:,.3f} to {r.ci_high:,.3f}','<0.001' if r.p_value<.001 else f'{r.p_value:.3f}',fmt(r.adjusted_diff)] for _,r in er.iterrows()], [135,55,55,55,100,45,55], 7),
 Spacer(1,8), Image('report/weekly_lift.png', width=500, height=200),
 P('Novelty: the per-user trend in the treatment effect is negative (p < 0.001). The 8-week average overstates the long-run effect.'),
 H('5. Bonus analyses'), H('Do night users order more by day?',3),
 P('No clear evidence. In the experiment, day orders per user differ by +0.03 (p = 0.28). A before/after comparison of night users with others gives -0.05 day orders per user (95% CI -0.11 to 0.01); this second comparison is not randomised.'),
 H('4-week night demand forecast',3),
 P(f"Recent 14-day level by city x weekday pattern. Backtest error (city-day MAPE): {csv('forecast_backtest').city_day_mape_pct[0]}%. It assumes the current policy and no growth or festival effects."),
 T([list(csv('night_forecast_weekly').columns)]+csv('night_forecast_weekly').values.tolist()),
 H('City break-even at Rs 25',3), T([list(csv('city_breakeven').columns)]+csv('city_breakeven').values.tolist()),
 H('6. AI judgment'),
 *B(['<b>Where AI helped:</b> profiling the data, writing the DuckDB cleaning and question SQL, the experiment code, the dashboard and the report drafts.',
     '<b>How it was checked:</b> all 12 answers were recomputed with separate pandas code (analysis/verify.py) and matched; the row bridge was reconciled; dashboard filters were tested.',
     '<b>Where it was wrong:</b> the first refund check joined refunds to orders on an identical order_id and reported all 10,005 as orphans. The real link is order_id plus a "-R" suffix. A 100% orphan rate was implausible, which exposed the wrong assumption.']),
 H('7. Limitations'),
 *B(['8 weeks of data; no festival season; withdrawal of free delivery was not tested.','Both groups share stores and riders, so one group can affect the other.',
     'Store consolidation and closure figures are scenarios, not measured results.','Weekly lift intervals are approximate (Poisson).']),
 PageBreak(), H('Appendix: queries')]
for block in re.findall(r'```sql\n(.*?)```', open('outputs/answers.md').read(), re.S):
    story += [Preformatted(f'-- Q{len([x for x in story if isinstance(x,Preformatted)])+1}\n'+block, S['Code'].clone('s', fontSize=6.5, leading=8, leftIndent=0), maxLineLength=115, newLineChars='')]
build('report/REPORT.pdf', story)
