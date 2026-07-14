-- Map local accounts to group accounts. Unmapped accounts are listed; with
-- run_settings.allow_unmapped they are posted to SUSPENSE (P&L-type for activity accounts,
-- asset-type for balance accounts), otherwise they are left out and the mapping assertion fails.

CREATE OR REPLACE TABLE unmapped_accounts AS
SELECT t.entity, t.local_account, MIN(t.month) AS first_month, COUNT(*) AS months,
       SUM(t.lc_amount) AS lc_amount
FROM tb_monthly t
LEFT JOIN mapping m ON m.entity = t.entity AND m.local_account = t.local_account
WHERE m.group_account IS NULL
GROUP BY t.entity, t.local_account;

CREATE OR REPLACE TABLE tb_mapped AS
SELECT t.entity, t.month, t.local_account, m.group_account, m.account_type, t.lc_amount
FROM tb_monthly t
JOIN mapping m ON m.entity = t.entity AND m.local_account = t.local_account
UNION ALL
SELECT t.entity, t.month, t.local_account, 'SUSPENSE' AS group_account,
       CASE WHEN c.basis = 'activity' THEN 'expense' ELSE 'asset' END AS account_type,
       t.lc_amount
FROM tb_monthly t
JOIN unmapped_accounts u ON u.entity = t.entity AND u.local_account = t.local_account
LEFT JOIN coa_local c ON c.entity = t.entity AND c.local_account = t.local_account
WHERE (SELECT allow_unmapped FROM run_settings);
