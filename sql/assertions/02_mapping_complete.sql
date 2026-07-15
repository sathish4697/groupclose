-- Every local account that carries a balance or activity maps to a group account.
SELECT entity, local_account, first_month, months, lc_amount
FROM unmapped_accounts
ORDER BY entity, local_account;
