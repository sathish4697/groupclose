-- The consolidated balance sheet balances in every month.
SELECT month, total_assets, total_liabilities, total_equity,
       total_assets - total_liabilities - total_equity AS difference_usd
FROM consol_balance_check
WHERE ABS(total_assets - total_liabilities - total_equity) > 0.005
ORDER BY month;
