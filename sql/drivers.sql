-- Risk drivers: exposure and day-on-day change by asset class (powers the drill-down).
SELECT as_of,
       portfolio,
       asset_class,
       exposure_usd_m,
       ROUND(exposure_usd_m - LAG(exposure_usd_m)
             OVER (PARTITION BY portfolio, asset_class ORDER BY as_of), 2) AS dod_change
FROM positions
ORDER BY as_of, portfolio, asset_class;
