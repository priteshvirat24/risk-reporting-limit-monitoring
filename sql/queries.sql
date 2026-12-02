-- Latest aggregate risk by type
SELECT as_of_date, risk_type, SUM(exposure_amount) exposure,
       MAX(limit_amount) limit_amount, SUM(exposure_amount)/MAX(limit_amount) utilization
FROM exposure_fact GROUP BY as_of_date, risk_type ORDER BY as_of_date, risk_type;

-- Breaches needing stakeholder attention
SELECT * FROM escalation_log WHERE severity IN ('HIGH','CRITICAL') ORDER BY as_of_date DESC, utilization DESC;

-- Day-on-day portfolio movement (SQLite window function)
SELECT as_of_date, desk, portfolio, risk_type, exposure_amount,
       exposure_amount - LAG(exposure_amount) OVER
       (PARTITION BY desk, portfolio, risk_type ORDER BY as_of_date) AS day_change
FROM exposure_fact ORDER BY as_of_date, desk, portfolio;
