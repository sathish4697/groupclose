-- Every entity trial balance sums to zero in local currency in every month.
SELECT entity, month, SUM(lc_amount) AS lc_difference
FROM tb_monthly
GROUP BY entity, month
HAVING ABS(SUM(lc_amount)) > 0.005
ORDER BY entity, month;
