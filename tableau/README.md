# Tableau dashboard guide

1. Run the pipeline and connect Tableau to `outputs/tableau_dashboard.csv` (or `outputs/risk_reporting.db`).
2. Set `as_of_date` to Date and `breach_flag` to a whole number.
3. Build KPI cards for latest exposure, max utilization, and active breaches.
4. Add a daily line chart (date vs exposure, color by risk type), utilization bars by risk type with a 100% reference line, and a detail table for warning/high/critical rows.
5. Add filters for date, risk type, and currency. Use `day_change` for day-on-day movement.

Calculated fields:

- `Utilization %`: `SUM([exposure_amount]) / MAX([limit_amount])`
- `Breach Status`: `IF [utilization] > 1 THEN "Breach" ELSEIF [utilization] >= 0.9 THEN "Near limit" ELSE "Within limit" END`
