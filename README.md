# Risk Reporting & Limit Monitoring Dashboard

![tests](https://github.com/priteshvirat24/risk-reporting-limit-monitoring/actions/workflows/ci.yml/badge.svg)
![python](https://img.shields.io/badge/python-3.10%2B-blue)
![sql](https://img.shields.io/badge/SQL-SQLite-lightgrey)
[![tableau](https://img.shields.io/badge/Tableau%20Public-live%20dashboard-orange)](https://public.tableau.com/app/profile/pritesh.virat/viz/RiskLimitMonitoringDashboard/RiskLimitMonitoring)

An automated **Python + SQL** pipeline that turns position-level exposures into a daily and weekly **limit-monitoring report**: it validates the feed, aggregates exposure to the level of each approved limit, flags warnings and breaches, logs every exception with an **escalation level**, tests that the report ties back to source, and produces **Tableau-ready outputs**, a dashboard preview and plain-English commentary.

> Synthetic data (fixed random seed) is used because real position data is confidential. The structure mirrors what a bank's market risk reporting team runs every morning.

![Dashboard preview](docs/images/dashboard_preview.png)

---

## The business problem

A bank sets a maximum exposure (a **limit**) for each portfolio. Every day someone has to add up the positions, compare them with the limits, and make sure the right people hear about it **before** a limit is crossed, and immediately if it is. Done by hand in spreadsheets, this is slow and error-prone: a duplicated row or a missing limit can produce a clean-looking but wrong report.

## Results (sample run, 5–16 Jan 2026)

| | |
|---|---|
| Raw feed | 92 rows received, 90 expected: **1 duplicate and 1 corrupted row caught**, 1 row quarantined |
| Portfolio-days monitored | 30 (3 portfolios × 10 business days) |
| Status | **4 BREACH**, 21 WARNING, 5 OK |
| Key finding | **Alpha breached its $110m limit on 4 consecutive days**, reaching **$123.61m (112.4%)**; escalated L2 → L3 |
| Driver | Alpha equity exposure grew from $43.37m to $65.97m |
| Early warning | Gamma at 91.5% and rising; at the recent pace it reaches its limit in ~3.5 business days |

Auto-generated note ([`outputs/commentary.md`](outputs/commentary.md)):

> **Alpha: BREACH** (day 4 of breach; L3: head of market risk, immediate). Exposure $123.61m vs $110m limit (112.4%), +3.23m day-on-day. Largest driver: Equity $65.97m (+1.97m today, 43.37m on 2026-01-05). Excess $13.61m. Action: desk head to provide a remediation plan by end of day.

## How it works

```mermaid
flowchart LR
    A[positions_raw.csv<br/>limits.csv] --> B[QA checks<br/>raw feed]
    B --> C[Remediate<br/>drop exact dupes,<br/>quarantine bad rows]
    C --> D{Blocking QA<br/>all PASS?}
    D -- no --> X[STOP<br/>report not published]
    D -- yes --> E[SQL: aggregate,<br/>LEFT JOIN limits,<br/>classify, LAG]
    E --> F[Exception log +<br/>escalation L1/L2/L3]
    F --> G[Tie-out tests]
    G --> H[CSVs + SQLite DB<br/>for Tableau]
    G --> I[Dashboard PNG +<br/>commentary]
```

| Step | Module | What it does |
|---|---|---|
| 1. Ingest | `pipeline.py` | Reads the raw position feed and approved limits |
| 2. QA | `quality.py` | Validity, completeness (full business-day grid), uniqueness and limit-coverage checks; remediates only unambiguous defects and **stops the run** if the clean data fails anything |
| 3. Monitor | `sql/daily_limit_report.sql` | Aggregates exposure to the grain of the limit, attaches the limit, computes utilisation, classifies OK / WARNING / BREACH / NO LIMIT, day-on-day change with `LAG` |
| 4. Drivers | `sql/drivers.sql` | Exposure and day-on-day change by asset class: powers the drill-down |
| 5. Weekly | `monitoring.py` | Week-end snapshot, peak utilisation, breach days (exposure is a stock, so days are never summed) |
| 6. Escalate | `escalation.py` | Deterministic exception IDs, breach age (new vs ongoing), escalation ladder, maker/checker |
| 7. Release tests | `pipeline.py` | Report total = source total; row count = grid; drivers sum to portfolio; first-day DoD blank |
| 8. Publish | `reporting.py` | CSVs, SQLite DB, dashboard PNG, commentary |

### The core SQL

```sql
WITH totals AS (                          -- aggregate to the grain of the limit
    SELECT as_of, portfolio, SUM(exposure_usd_m) AS exposure
    FROM positions GROUP BY as_of, portfolio
),
scored AS (
    SELECT t.*, l.limit_usd_m, l.warn_pct, l.risk_owner,
           ROUND(t.exposure / l.limit_usd_m, 4) AS utilisation
    FROM totals t
    LEFT JOIN limits l ON l.portfolio = t.portfolio   -- never drop a portfolio with no limit
)
SELECT as_of, portfolio, exposure, limit_usd_m, utilisation,
       CASE WHEN limit_usd_m IS NULL     THEN 'NO LIMIT'
            WHEN exposure > limit_usd_m  THEN 'BREACH'
            WHEN utilisation >= warn_pct THEN 'WARNING'
            ELSE 'OK' END AS status,
       exposure - LAG(exposure) OVER (PARTITION BY portfolio ORDER BY as_of) AS dod_change
FROM scored;
```

## Controls built in

| Control | Type | Where |
|---|---|---|
| Feed validation (dates, nulls, negatives, duplicates, full grid, limit coverage) | Preventive | `quality.run_checks` |
| Quarantine instead of filling missing values | Preventive | `quality.remediate` |
| Run stops if clean data fails any check | Preventive | `quality.assert_clean` |
| Report ties to source, drivers sum to totals | Detective | `pipeline.tie_out` |
| `LEFT JOIN` + `NO LIMIT` status so nothing disappears | Preventive | SQL |
| Deterministic exception IDs (re-runs don't duplicate) | Audit trail | `escalation.py` |
| Maker / checker fields on every exception | Segregation of duties | `escalation.py` |
| Unit tests incl. boundary cases (79.9% / 80% / 100% / 100.1%) | Detective | `tests/` + CI |

## Quick start

```bash
git clone https://github.com/priteshvirat24/risk-reporting-limit-monitoring.git
cd risk-reporting-limit-monitoring
python -m venv .venv && source .venv/bin/activate      # Windows: .venv\Scripts\activate
pip install -r requirements.txt

python -m risk_dashboard            # run the pipeline (add --regenerate to rebuild the data)
pytest -q                           # 6 tests
sqlite3 outputs/risk_reporting.db < sql/stakeholder_queries.sql   # optional ad-hoc queries
```

## Outputs

| File | Grain | Use |
|---|---|---|
| `outputs/daily_report.csv` | date × portfolio | Main Tableau source: exposure, limit, utilisation, status, DoD |
| `outputs/drivers.csv` | date × portfolio × asset class | Drill-down source |
| `outputs/weekly_report.csv` | ISO week × portfolio | Weekly pack |
| `outputs/exception_log.csv` | exception | Warnings and breaches with escalation level, breach age, owner |
| `outputs/qa_report.csv` / `quarantine.csv` | check / row | Evidence of the data-quality controls |
| `outputs/commentary.md` | — | Stakeholder note, most severe first |
| `outputs/risk_reporting.db` | — | All tables in SQLite (Tableau or SQL); created on each run |

## Tableau dashboard

The dashboard has four linked sheets: **Exposure Trend** (line, limit as dashed reference line), **Utilisation Today** (bar, 80% and 100% reference lines), **Status Heat-map** (highlight table) and **Drivers** (bar by asset class). A filter action from the trend and heat-map to Drivers gives one-click drill-down. Step-by-step build and calculated fields: [`tableau/README.md`](tableau/README.md).

**Live dashboard:** [Risk Limit Monitoring Dashboard on Tableau Public](https://public.tableau.com/app/profile/pritesh.virat/viz/RiskLimitMonitoringDashboard/RiskLimitMonitoring). Click a heat-map cell to drill into that portfolio-day's drivers.

## Project structure

```
risk_dashboard/
  __main__.py      CLI entry point
  data_gen.py      reproducible synthetic feed (seed 42) with injected defects
  quality.py       data-quality checks, remediation, blocking gate
  monitoring.py    runs the SQL, builds the weekly view
  escalation.py    exception log, breach age, escalation ladder
  reporting.py     dashboard PNG and commentary
  pipeline.py      orchestration and tie-out tests
sql/               daily_limit_report.sql, drivers.sql, stakeholder_queries.sql
data/              positions_raw.csv, limits.csv
outputs/           sample outputs from the latest run
tableau/           dashboard build guide
tests/             pytest suite (run in GitHub Actions)
```

## Design decisions

- **Aggregate to the limit's grain before comparing.** Limits are per portfolio, so positions are summed per date × portfolio first. Comparing a single position with a portfolio limit makes everything look safe.
- **Breach is strictly greater than the limit.** Exactly 100% is "at the limit", a WARNING; this is a policy choice and is covered by a test.
- **Never fill a missing number.** The null exposure is quarantined for the data owner rather than carried forward or zeroed.
- **Weekly = snapshot + peak + breach days.** Exposure is a point-in-time stock; summing five daily values would count the same positions five times.

## Limitations and next steps

- Synthetic data; one limit type (gross exposure). Real frameworks also limit VaR, DV01, stress loss and concentration.
- Limits are static; production limits are versioned with effective dates and approvals.
- Next: schedule after the feed lands, email the exception summary, multi-currency conversion, limit versioning.

---

Author: **Pritesh Kumar** · B.Tech, MNIT Jaipur · [LinkedIn](https://linkedin.com/in/pritesh-virat)
