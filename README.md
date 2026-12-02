# Risk Reporting & Limit Monitoring Dashboard

A portfolio-ready risk reporting pipeline using Python, SQLite SQL, and Tableau-ready extracts. It ingests synthetic portfolio exposures, validates data quality, calculates utilization and breaches, creates daily/weekly risk packs, and records escalation events.

## Quick start

```bash
python -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
python -m risk_dashboard.pipeline --input data/exposures.csv --limits data/limits.csv --output outputs --db outputs/risk_reporting.db
```

Run from the repository root. The command writes validated rows, daily and weekly aggregates, breach/escalation logs, QA results, a Tableau dashboard extract, and a SQLite database.

## Project layout

- `src/risk_dashboard/`: ingestion, validation, aggregation, monitoring, exports
- `sql/schema.sql`, `sql/queries.sql`: relational schema and stakeholder queries
- `data/`: reproducible synthetic input data and configured limits
- `tableau/`: dashboard build guide and calculated fields
- `outputs/`: generated artifacts (ignored by Git)

## QA and controls

The pipeline checks required columns, parseable dates/numbers, duplicate exposure keys, nonnegative values, complete risk dimensions, and limit coverage. Invalid data is written to a rejects file and stops reporting to avoid silently publishing incomplete packs. Input is fictional and intended for demonstration only.

## Tableau dashboard

Connect Tableau to `outputs/tableau_dashboard.csv` or the SQLite database. Recommended views: KPI cards for total exposure and active breaches; daily exposure trend; utilization by desk and risk type; breach table with severity and escalation status; day-over-day movement by portfolio. See `tableau/README.md`.

## Example outputs

The sample dataset spans multiple desks, risk types, portfolios, and dates. Limit utilization is `exposure / limit`; a breach occurs when utilization is greater than 100%. Escalation severity is critical at 110%+, high at 100%+, and warning at 90%+.
