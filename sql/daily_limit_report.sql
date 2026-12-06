-- Daily limit report: one row per business day x portfolio.
-- Inputs : positions (as_of, portfolio, asset_class, exposure_usd_m)
--          limits    (portfolio, limit_usd_m, warn_pct, risk_owner)
WITH totals AS (                          -- (a) aggregate to the grain of the limit
    SELECT as_of, portfolio, SUM(exposure_usd_m) AS exposure
    FROM positions
    GROUP BY as_of, portfolio
),
scored AS (                               -- (b) attach the approved limit
    SELECT t.as_of, t.portfolio, t.exposure,
           l.limit_usd_m, l.warn_pct, l.risk_owner,
           ROUND(t.exposure / l.limit_usd_m, 4) AS utilisation
    FROM totals t
    LEFT JOIN limits l                    -- LEFT: a portfolio with no limit is kept and flagged,
           ON l.portfolio = t.portfolio   --       never silently dropped
)
SELECT as_of,
       portfolio,
       ROUND(exposure, 2) AS exposure,
       limit_usd_m,
       utilisation,
       CASE                               -- (c) classify; order matters, most severe first
           WHEN limit_usd_m IS NULL     THEN 'NO LIMIT'
           WHEN exposure > limit_usd_m  THEN 'BREACH'      -- strictly above the limit
           WHEN utilisation >= warn_pct THEN 'WARNING'     -- early-warning threshold (80%)
           ELSE 'OK'
       END AS status,
       ROUND(exposure - LAG(exposure) OVER (PARTITION BY portfolio ORDER BY as_of), 2)
           AS dod_change,                 -- (d) day-on-day move; NULL on the first day
       risk_owner
FROM scored
ORDER BY as_of, portfolio;
