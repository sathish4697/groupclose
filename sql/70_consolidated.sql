-- Consolidated trial balance, balance sheet, income statement and CTA roll-forward.
-- The CTA in the consolidated statements is the analytic figure, not the balancing one.

CREATE OR REPLACE TABLE cta_lines AS
SELECT entity, month, 'CTA' AS group_account, 'equity' AS account_type,
       -closing_usd AS usd_amount
FROM cta_rollforward;

CREATE OR REPLACE TABLE entity_tb_usd AS
SELECT entity, month, group_account, account_type, usd_amount FROM tb_translated
UNION ALL
SELECT entity, month, group_account, account_type, usd_amount FROM cta_lines;

CREATE OR REPLACE TABLE consol_tb AS
SELECT l.month, l.group_account, l.account_type,
       COALESCE(g.name, l.group_account) AS name,
       COALESCE(g.section, 'Unclassified') AS section,
       COALESCE(g.sort_order, 999) AS sort_order,
       CAST(SUM(l.usd_amount) AS DECIMAL(38, 8)) AS usd_amount
FROM (SELECT month, group_account, account_type, usd_amount FROM entity_tb_usd
      UNION ALL
      SELECT month, group_account, account_type, usd_amount FROM eliminations) l
LEFT JOIN group_accounts g ON g.group_account = l.group_account
GROUP BY l.month, l.group_account, l.account_type, g.name, g.section, g.sort_order;

-- Balance sheet in natural signs: assets debit-positive, liabilities and equity
-- credit-positive. Retained earnings includes the month's result and dividends.
CREATE OR REPLACE TABLE consol_bs AS
SELECT month, account_type, group_account, name, section, sort_order, amount
FROM (
    SELECT month, account_type, group_account, name, section, sort_order,
           CASE WHEN account_type = 'asset' THEN usd_amount ELSE -usd_amount END AS amount
    FROM consol_tb
    WHERE account_type IN ('asset', 'liability')
       OR group_account IN ('SHARE_CAPITAL', 'CTA')
    UNION ALL
    SELECT t.month, 'equity', 'RETAINED_EARNINGS', 'Retained earnings (including result for the month)',
           'Equity',
           COALESCE((SELECT MAX(sort_order) FROM group_accounts
                     WHERE group_account = 'RETAINED_EARNINGS'), 999),
           CAST(-SUM(t.usd_amount) AS DECIMAL(38, 8))
    FROM consol_tb t
    WHERE t.account_type IN ('revenue', 'expense')
       OR t.group_account IN ('RETAINED_EARNINGS', 'DIVIDENDS')
    GROUP BY t.month
)
WHERE amount <> 0;

CREATE OR REPLACE TABLE consol_balance_check AS
SELECT month,
       CAST(SUM(CASE WHEN account_type = 'asset' THEN amount ELSE 0 END) AS DECIMAL(38, 8))
           AS total_assets,
       CAST(SUM(CASE WHEN account_type = 'liability' THEN amount ELSE 0 END) AS DECIMAL(38, 8))
           AS total_liabilities,
       CAST(SUM(CASE WHEN account_type = 'equity' THEN amount ELSE 0 END) AS DECIMAL(38, 8))
           AS total_equity
FROM consol_bs
GROUP BY month;

-- Income statement: profit-positive (revenue positive, expenses negative).
CREATE OR REPLACE TABLE consol_is AS
SELECT month, group_account, name, section, sort_order, -usd_amount AS amount
FROM consol_tb
WHERE account_type IN ('revenue', 'expense') AND usd_amount <> 0;

CREATE OR REPLACE TABLE consol_net_income AS
SELECT month, CAST(SUM(amount) AS DECIMAL(38, 8)) AS net_income FROM consol_is GROUP BY month;

CREATE OR REPLACE TABLE consol_cta_rollforward AS
SELECT month,
       CAST(SUM(opening_usd) AS DECIMAL(38, 8)) AS opening_usd,
       CAST(SUM(net_asset_effect) AS DECIMAL(38, 8)) AS net_asset_effect,
       CAST(SUM(income_effect) AS DECIMAL(38, 8)) AS income_effect,
       CAST(SUM(dividend_effect) AS DECIMAL(38, 8)) AS dividend_effect,
       CAST(SUM(closing_usd) AS DECIMAL(38, 8)) AS closing_usd
FROM cta_rollforward
GROUP BY month;
