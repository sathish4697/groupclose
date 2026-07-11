-- Master data: entities, charts of accounts, mapping, FX rates and the month calendar.

CREATE OR REPLACE TABLE entities AS
SELECT entity, functional_currency, NULLIF(parent, '') AS parent, formation_date
FROM read_csv('{{data_dir}}/entities.csv', header = true, columns = {
    'entity': 'VARCHAR', 'functional_currency': 'VARCHAR', 'parent': 'VARCHAR',
    'formation_date': 'DATE'});

CREATE OR REPLACE TABLE group_accounts AS
SELECT group_account, name, account_type, section, sort_order
FROM read_csv('{{data_dir}}/group_accounts.csv', header = true, columns = {
    'group_account': 'VARCHAR', 'name': 'VARCHAR', 'account_type': 'VARCHAR',
    'section': 'VARCHAR', 'sort_order': 'INTEGER'});

CREATE OR REPLACE TABLE coa_local AS
SELECT entity, local_account, name, basis, NULLIF(counterparty, '') AS counterparty
FROM read_csv('{{data_dir}}/coa_local.csv', header = true, columns = {
    'entity': 'VARCHAR', 'local_account': 'VARCHAR', 'name': 'VARCHAR', 'basis': 'VARCHAR',
    'counterparty': 'VARCHAR'});

CREATE OR REPLACE TABLE mapping AS
SELECT entity, local_account, group_account, account_type
FROM read_csv('{{data_dir}}/mapping.csv', header = true, columns = {
    'entity': 'VARCHAR', 'local_account': 'VARCHAR', 'group_account': 'VARCHAR',
    'account_type': 'VARCHAR'});

CREATE OR REPLACE TABLE fx_rates AS
SELECT month, currency,
       CAST(closing AS DECIMAL(18, 6)) AS closing,
       CAST(average AS DECIMAL(18, 6)) AS average,
       CAST(historical AS DECIMAL(18, 6)) AS historical
FROM read_csv('{{data_dir}}/fx_rates.csv', header = true, columns = {
    'month': 'VARCHAR', 'currency': 'VARCHAR', 'closing': 'DECIMAL(18,6)',
    'average': 'DECIMAL(18,6)', 'historical': 'DECIMAL(18,6)'});

-- idx 1 is the opening month (the month-end before the first trial balance month).
CREATE OR REPLACE TABLE calendar AS
SELECT month,
       ROW_NUMBER() OVER (ORDER BY month) AS idx,
       LAG(month) OVER (ORDER BY month) AS prev_month
FROM (SELECT DISTINCT month FROM fx_rates);
