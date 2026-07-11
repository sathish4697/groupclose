-- Intercompany document lines as booked by each side. Debit-positive local amounts;
-- tx_amount is the positive transaction-currency amount of the document.

CREATE OR REPLACE TABLE ic_lines AS
SELECT entity, counterparty, ic_doc_id, group_account, lc_amount, tx_amount, tx_currency,
       tx_date, strftime(tx_date, '%Y-%m') AS month, spot_rate
FROM read_csv('{{data_dir}}/ic_lines.csv', header = true, columns = {
    'entity': 'VARCHAR', 'counterparty': 'VARCHAR', 'ic_doc_id': 'VARCHAR',
    'group_account': 'VARCHAR', 'lc_amount': 'DECIMAL(18,2)', 'tx_amount': 'DECIMAL(18,2)',
    'tx_currency': 'VARCHAR', 'tx_date': 'DATE', 'spot_rate': 'DECIMAL(18,6)'});
