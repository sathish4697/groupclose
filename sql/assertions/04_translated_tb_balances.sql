-- The translated trial balance, with the analytic CTA as its equity line, sums to zero.
SELECT t.entity, t.month, SUM(t.usd_amount) + MAX(-r.closing_usd) AS difference_usd
FROM tb_translated t
JOIN cta_rollforward r ON r.entity = t.entity AND r.month = t.month
GROUP BY t.entity, t.month
HAVING ABS(SUM(t.usd_amount) + MAX(-r.closing_usd)) > 0.01
ORDER BY t.entity, t.month;
