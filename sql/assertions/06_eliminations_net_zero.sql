-- Each elimination type nets to zero in every month.
SELECT month, elim_type, SUM(usd_amount) AS net_usd
FROM eliminations
GROUP BY month, elim_type
HAVING ABS(SUM(usd_amount)) > 0.005
ORDER BY month, elim_type;
