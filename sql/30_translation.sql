-- Current-rate translation into USD. All arithmetic is DECIMAL; nothing is rounded here.
--   assets and liabilities  -> closing rate of the month
--   share capital           -> historical rate
--   month P&L               -> average rate of that month
--   dividends               -> spot rate on the declaration date (dividends.csv)
--   retained earnings       -> rolled forward in USD from the opening balance

CREATE OR REPLACE TABLE entity_rates AS
SELECT e.entity, c.month, c.idx, c.prev_month,
       r.closing AS closing_rate, r.average AS average_rate, r.historical AS historical_rate,
       p.closing AS prev_closing_rate
FROM entities e
CROSS JOIN calendar c
JOIN fx_rates r ON r.currency = e.functional_currency AND r.month = c.month
LEFT JOIN fx_rates p ON p.currency = e.functional_currency AND p.month = c.prev_month;

CREATE OR REPLACE TABLE dividend_translation AS
SELECT entity, month,
       CAST(SUM(lc_amount) AS DECIMAL(18, 2)) AS div_lc,
       CAST(SUM(lc_amount * spot_rate) AS DECIMAL(24, 8)) AS div_usd
FROM dividends
GROUP BY entity, month;

CREATE OR REPLACE TABLE tb_translated_pre AS
WITH base AS (
    SELECT t.entity, t.month, t.local_account, t.group_account, t.account_type, t.lc_amount,
           CASE WHEN t.group_account = 'SHARE_CAPITAL' THEN 'historical'
                WHEN t.group_account = 'RETAINED_EARNINGS' THEN 'rolled'
                WHEN t.group_account = 'DIVIDENDS' THEN 'spot'
                WHEN t.account_type IN ('asset', 'liability') THEN 'closing'
                ELSE 'average' END AS rate_basis,
           r.closing_rate, r.average_rate, r.historical_rate, d.div_lc, d.div_usd
    FROM tb_mapped t
    JOIN entity_rates r ON r.entity = t.entity AND r.month = t.month
    LEFT JOIN dividend_translation d ON d.entity = t.entity AND d.month = t.month
)
SELECT entity, month, local_account, group_account, account_type, lc_amount, rate_basis,
       CASE rate_basis WHEN 'closing' THEN closing_rate
                       WHEN 'average' THEN average_rate
                       WHEN 'historical' THEN historical_rate END AS rate,
       CASE rate_basis
           WHEN 'closing' THEN CAST(lc_amount * closing_rate AS DECIMAL(38, 8))
           WHEN 'average' THEN CAST(lc_amount * average_rate AS DECIMAL(38, 8))
           WHEN 'historical' THEN CAST(lc_amount * historical_rate AS DECIMAL(38, 8))
           WHEN 'spot' THEN CASE
               WHEN div_lc IS NULL THEN CAST(0 AS DECIMAL(38, 8))
               WHEN lc_amount = div_lc THEN CAST(div_usd AS DECIMAL(38, 8))
               ELSE CAST(lc_amount * div_usd / div_lc AS DECIMAL(38, 8)) END
       END AS usd_amount
FROM base;

CREATE OR REPLACE TABLE entity_month_flows AS
SELECT entity, month,
       CAST(SUM(CASE WHEN account_type IN ('revenue', 'expense') THEN usd_amount ELSE 0 END)
            AS DECIMAL(38, 8)) AS pl_usd,
       CAST(SUM(CASE WHEN group_account = 'DIVIDENDS' THEN usd_amount ELSE 0 END)
            AS DECIMAL(38, 8)) AS dividends_usd
FROM tb_translated_pre
GROUP BY entity, month;

-- Retained earnings brought forward into each month, in USD (debit-positive):
-- opening balance plus every earlier month's translated result and dividends.
CREATE OR REPLACE TABLE re_roll AS
SELECT f.entity, f.month,
       CAST(-o.retained_earnings_usd
            + COALESCE(SUM(f.pl_usd + f.dividends_usd) OVER (
                  PARTITION BY f.entity ORDER BY c.idx
                  ROWS BETWEEN UNBOUNDED PRECEDING AND 1 PRECEDING), 0)
            AS DECIMAL(38, 8)) AS re_bf_usd
FROM entity_month_flows f
JOIN calendar c ON c.month = f.month
JOIN opening_equity o ON o.entity = f.entity;

CREATE OR REPLACE TABLE tb_translated AS
SELECT p.entity, p.month, p.local_account, p.group_account, p.account_type, p.lc_amount,
       p.rate_basis, p.rate,
       CASE WHEN p.rate_basis = 'rolled' THEN r.re_bf_usd ELSE p.usd_amount END AS usd_amount
FROM tb_translated_pre p
LEFT JOIN re_roll r ON r.entity = p.entity AND r.month = p.month;
