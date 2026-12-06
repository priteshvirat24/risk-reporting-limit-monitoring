# Building the Tableau dashboard

Tool: **Tableau Public** (free) or Tableau Desktop. Run `python -m risk_dashboard` first so `outputs/` is current.

## 1. Connect
1. Start page → **Connect → To a File → Text file** → `outputs/daily_report.csv`.
2. On the Data Source page check the type icons: `as_of` = Date, `exposure`, `limit_usd_m`, `utilisation`, `dod_change` = Number, `portfolio`, `status` = String.
3. **Data → New Data Source → Text file** → `outputs/drivers.csv`. Keep it a separate source; joining it to the daily report would repeat each portfolio total once per asset class (fan-out).

## 2. Sheets
| Sheet | Build | Check |
|---|---|---|
| **Exposure Trend** | `as_of` → Columns (right-click → continuous **Day**), `exposure` → Rows, `portfolio` → Color, Marks = Line. Add `limit_usd_m` as a dual axis (synchronised, dashed) for the limit lines. Tooltip: status, dod_change. | Alpha 16 Jan = 123.61 |
| **Utilisation Today** | `portfolio` → Rows, `AVG(utilisation)` → Columns, `status` → Color, filter `as_of` to the latest date (`[as_of] = {MAX([as_of])}` = True). Analytics → Reference lines at 0.8 and 1.0. | Alpha 112.4% red |
| **Status Heat-map** | `portfolio` → Rows, `as_of` → Columns (discrete Day), Marks = Square, `status` → Color (OK green, WARNING amber, BREACH red), `utilisation` → Label. | Alpha red from 13 Jan |
| **Drivers** | drivers source: `asset_class` → Rows, `exposure_usd_m` → Columns (bar), `dod_change` → Label, `portfolio` and `as_of` → Filters. | Alpha 16 Jan: 65.97 + 38.24 + 19.40 = 123.61 |

## 3. Dashboard and drill-down
1. **New Dashboard**, size Automatic; drag the four sheets in (trend top-left, utilisation top-right, heat-map bottom-left, drivers bottom-right). Add a Text object with the title and as-of date.
2. **Dashboard → Actions → Add Action → Filter**: source = Exposure Trend + Status Heat-map, run on **Select**, target = Drivers, clearing = **Show all values**, Selected fields: `portfolio → portfolio`, `as_of → as_of`.
3. Optional hierarchy in the drivers source: drag `asset_class` onto `portfolio` in the Data pane → ⊞ on the pill expands Portfolio → Asset Class.

## 4. Calculated fields
```
// Status cross-check (must agree with the SQL status on every row)
IF ISNULL([limit_usd_m]) THEN "NO LIMIT"
ELSEIF [exposure] > [limit_usd_m] THEN "BREACH"
ELSEIF [exposure] / [limit_usd_m] >= [warn_pct] THEN "WARNING"
ELSE "OK" END

// Excess over limit
MAX([exposure] - [limit_usd_m], 0)

// Latest day only
[as_of] = {MAX([as_of])}

// What-if warning level (create a parameter "Warning Level", 0.70-0.95)
IF [exposure] / [limit_usd_m] >= [Warning Level] THEN "WARNING" ELSE "OK" END
```

## 5. Release checklist
- [ ] 16 Jan totals match the CSV: Alpha 123.61, Beta 98.10, Gamma 82.34
- [ ] 4 BREACH portfolio-days, all Alpha (13–16 Jan)
- [ ] Tableau status calc agrees with SQL status on all 30 rows
- [ ] Drivers sum to the portfolio total for the selected mark
- [ ] First-day DoD shows blank, not 0; clearing a selection shows all data

Published version: [https://public.tableau.com/app/profile/pritesh.virat/viz/RiskLimitMonitoringDashboard/RiskLimitMonitoring](https://public.tableau.com/app/profile/pritesh.virat/viz/RiskLimitMonitoringDashboard/RiskLimitMonitoring). Built with Tableau Public web authoring from `daily_report` and `drivers` related on `as_of` + `portfolio`; the heat-map is the filter source and the trend ignores actions so it always shows the full period.
