-- Ledger inputs: local trial balances, opening equity and dividends.
-- Debit-positive. Balance-sheet accounts carry the month-end balance (retained earnings is
-- the balance brought forward before the month's result), P&L and dividend accounts carry the
-- month's activity.

CREATE OR REPLACE TABLE tb_monthly AS
SELECT entity, month, local_account, amount AS lc_amount
FROM read_csv('{{data_dir}}/tb_monthly.csv', header = true, columns = {
    'entity': 'VARCHAR', 'month': 'VARCHAR', 'local_account': 'VARCHAR',
    'amount': 'DECIMAL(18,2)'});

CREATE OR REPLACE TABLE opening_equity AS
SELECT entity, share_capital_lc, share_capital_usd, retained_earnings_lc,
       retained_earnings_usd, cta_usd
FROM read_csv('{{data_dir}}/opening_equity.csv', header = true, columns = {
    'entity': 'VARCHAR', 'share_capital_lc': 'DECIMAL(18,2)',
    'share_capital_usd': 'DECIMAL(18,2)', 'retained_earnings_lc': 'DECIMAL(18,2)',
    'retained_earnings_usd': 'DECIMAL(18,2)', 'cta_usd': 'DECIMAL(18,2)'});

CREATE OR REPLACE TABLE dividends AS
SELECT entity, declaration_date, strftime(declaration_date, '%Y-%m') AS month,
       lc_amount, spot_rate
FROM read_csv('{{data_dir}}/dividends.csv', header = true, columns = {
    'entity': 'VARCHAR', 'declaration_date': 'DATE', 'lc_amount': 'DECIMAL(18,2)',
    'spot_rate': 'DECIMAL(18,6)'});
