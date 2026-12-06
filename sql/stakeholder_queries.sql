-- Ad-hoc queries a risk manager might ask, run against outputs/risk_reporting.db
-- (sqlite3 outputs/risk_reporting.db < sql/stakeholder_queries.sql)

-- 1. Which portfolios are in breach today, largest first?
SELECT portfolio, exposure, limit_usd_m, ROUND(utilisation * 100, 1) AS util_pct, dod_change
FROM daily_report
WHERE as_of = (SELECT MAX(as_of) FROM daily_report) AND status = 'BREACH'
ORDER BY utilisation DESC;

-- 2. Peak utilisation per portfolio and the day it happened
SELECT portfolio, as_of, ROUND(utilisation * 100, 1) AS peak_util_pct
FROM (SELECT d.*, ROW_NUMBER() OVER (PARTITION BY portfolio ORDER BY utilisation DESC) AS rn
      FROM daily_report d)
WHERE rn = 1;

-- 3. Consecutive breach days (breach age) per portfolio as of the latest date
SELECT portfolio, MAX(breach_age) AS current_breach_age_days
FROM exception_log
WHERE as_of = (SELECT MAX(as_of) FROM exception_log)
GROUP BY portfolio;

-- 4. Which asset class drove the biggest move today?
SELECT portfolio, asset_class, exposure_usd_m, dod_change
FROM drivers
WHERE as_of = (SELECT MAX(as_of) FROM drivers)
ORDER BY dod_change DESC
LIMIT 3;
