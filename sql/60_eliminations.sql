-- Consolidation eliminations, in USD, debit-positive, keyed by subsidiary (the pair partner).
--   ic_balances : IC receivable/payable and loan balances; the residual goes to IC_SUSPENSE
--   ic_pnl      : IC revenue/expense/interest and remeasurement; the residual is split into
--                 IC_FX_DIFF (FX part) and IC_BOOKING_DIFF (timing and amount part), both
--                 taken from the document-level reconciliation, so a mismatch with the ledger
--                 leaves the entry unbalanced
--   dividend    : dividend income against dividends declared
--   investment  : parent's investment against subsidiary share capital at historical rates

CREATE OR REPLACE TABLE elim_source AS
SELECT t.month, t.group_account, t.account_type,
       CASE WHEN e.parent IS NULL THEN COALESCE(c.counterparty, 'UNPAIRED')
            ELSE t.entity END AS pair_entity,
       CASE WHEN t.group_account IN ('IC_RECEIVABLE', 'IC_PAYABLE', 'IC_LOAN_RECEIVABLE',
                                     'IC_LOAN_PAYABLE') THEN 'ic_balances'
            WHEN t.group_account IN ('IC_REVENUE', 'IC_EXPENSE', 'IC_INTEREST_INCOME',
                                     'IC_INTEREST_EXPENSE', 'IC_REMEAS_FX') THEN 'ic_pnl'
            WHEN t.group_account IN ('DIVIDEND_INCOME', 'DIVIDENDS') THEN 'dividend'
            ELSE 'investment' END AS elim_type,
       t.usd_amount
FROM tb_translated t
JOIN entities e ON e.entity = t.entity
LEFT JOIN coa_local c ON c.entity = t.entity AND c.local_account = t.local_account
WHERE t.group_account IN ('IC_RECEIVABLE', 'IC_PAYABLE', 'IC_LOAN_RECEIVABLE', 'IC_LOAN_PAYABLE',
                          'IC_REVENUE', 'IC_EXPENSE', 'IC_INTEREST_INCOME',
                          'IC_INTEREST_EXPENSE', 'IC_REMEAS_FX', 'DIVIDEND_INCOME',
                          'INVESTMENT_IN_SUBS')
   OR (t.group_account IN ('DIVIDENDS', 'SHARE_CAPITAL') AND e.parent IS NOT NULL);

CREATE OR REPLACE TABLE elim_removals AS
SELECT month, elim_type, pair_entity, group_account, account_type,
       CAST(-SUM(usd_amount) AS DECIMAL(38, 8)) AS usd_amount
FROM elim_source
GROUP BY month, elim_type, pair_entity, group_account, account_type;

CREATE OR REPLACE TABLE elim_pnl_pairs AS
SELECT DISTINCT month, pair_entity FROM elim_removals WHERE elim_type = 'ic_pnl'
UNION
SELECT month, buyer FROM ic_booking_flow WHERE flow_usd <> 0
UNION
SELECT month, entity FROM ic_fx_by_entity_month WHERE fx_usd <> 0;

CREATE OR REPLACE TABLE eliminations AS
SELECT month, elim_type, pair_entity, group_account, account_type, usd_amount
FROM elim_removals
UNION ALL
SELECT month, 'ic_balances', pair_entity, 'IC_SUSPENSE', 'asset',
       CAST(-SUM(usd_amount) AS DECIMAL(38, 8))
FROM elim_removals
WHERE elim_type = 'ic_balances'
GROUP BY month, pair_entity
UNION ALL
SELECT p.month, 'ic_pnl', p.pair_entity, 'IC_BOOKING_DIFF', 'expense',
       CAST(-COALESCE(f.flow_usd, 0) AS DECIMAL(38, 8))
FROM elim_pnl_pairs p
LEFT JOIN ic_booking_flow f ON f.buyer = p.pair_entity AND f.month = p.month
UNION ALL
SELECT p.month, 'ic_pnl', p.pair_entity, 'IC_FX_DIFF', 'expense',
       CAST(-COALESCE(x.fx_usd, 0) AS DECIMAL(38, 8))
FROM elim_pnl_pairs p
LEFT JOIN ic_fx_by_entity_month x ON x.entity = p.pair_entity AND x.month = p.month;
