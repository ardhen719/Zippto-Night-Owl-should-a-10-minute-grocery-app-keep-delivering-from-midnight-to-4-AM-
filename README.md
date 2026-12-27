# Zippto Night Owl (India AI Open, Round 2, Data Analyst Build)

**Verdict:** nights lose Rs 21.52 per order. End free delivery; keep nights only on a 4-week probation with fewer night stores in Gurugram and Hyderabad.

| Deliverable | Where |
|---|---|
| Report | [report/REPORT.pdf](report/REPORT.pdf) |
| CFO memo (1 page) | [report/CFO_MEMO.pdf](report/CFO_MEMO.pdf) |
| 12 answers with queries | [outputs/answers.md](outputs/answers.md) |
| SQL | [sql/](sql/) |
| Live dashboard | _add your Streamlit link here_ |

## Run it
1. Download the competition dataset and unzip it into `data/raw/`.
2. `pip install -r requirements.txt -r requirements-analysis.txt`
3. `python build.py && python analysis/experiment.py && python analysis/bonus.py && python analysis/verify.py`
4. `python report/make_report.py`
5. `streamlit run app.py`
