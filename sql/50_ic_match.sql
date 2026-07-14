-- Pair intercompany lines by ic_doc_id and classify each document.
--   timing: the two sides book the document in different months
--   amount: the transaction-currency amounts disagree (or only one side booked it)
--   fx:     the amounts agree; the USD difference comes from booking at the transaction-date
--           spot and translating at the monthly average
-- A document's difference is split into a booking part (timing or amount, reported as a close
-- issue) and an FX part. Sign convention: seller side minus buyer side.

CREATE OR REPLACE TABLE ic_line_detail AS
SELECT l.entity, l.counterparty, l.ic_doc_id, l.group_account, l.lc_amount, l.tx_amount,
       l.tx_currency, l.month,
       CASE WHEN l.group_account IN ('IC_RECEIVABLE', 'IC_REVENUE', 'IC_INTEREST_INCOME',
                                     'IC_LOAN_RECEIVABLE')
            THEN 'seller' ELSE 'buyer' END AS side,
       l.group_account IN ('IC_REVENUE', 'IC_EXPENSE', 'IC_INTEREST_INCOME',
                           'IC_INTEREST_EXPENSE') AS is_pnl,
       CASE WHEN l.group_account IN ('IC_REVENUE', 'IC_EXPENSE', 'IC_INTEREST_INCOME',
                                     'IC_INTEREST_EXPENSE')
            THEN CAST(l.lc_amount * r.average_rate AS DECIMAL(38, 8))
            ELSE CAST(l.lc_amount * r.closing_rate AS DECIMAL(38, 8)) END AS usd_amount
FROM ic_lines l
JOIN entity_rates r ON r.entity = l.entity AND r.month = l.month;

CREATE OR REPLACE TABLE ic_doc_sides AS
SELECT ic_doc_id, side, MIN(entity) AS entity, MIN(counterparty) AS counterparty,
       MIN(month) AS month, MAX(tx_amount) AS tx_amount, MIN(tx_currency) AS tx_currency,
       CAST(ABS(COALESCE(SUM(CASE WHEN is_pnl THEN usd_amount END), 0)) AS DECIMAL(38, 8))
           AS pnl_usd,
       MAX(CASE WHEN group_account IN ('IC_REVENUE', 'IC_EXPENSE') THEN 'fee'
                WHEN group_account IN ('IC_INTEREST_INCOME', 'IC_INTEREST_EXPENSE') THEN 'interest'
                WHEN group_account IN ('IC_LOAN_RECEIVABLE', 'IC_LOAN_PAYABLE') THEN 'loan'
           END) AS kind
FROM ic_line_detail
GROUP BY ic_doc_id, side;

CREATE OR REPLACE TABLE ic_docs AS
SELECT COALESCE(s.ic_doc_id, b.ic_doc_id) AS ic_doc_id,
       COALESCE(s.kind, b.kind) AS kind,
       COALESCE(s.entity, b.counterparty) AS seller,
       COALESCE(b.entity, s.counterparty) AS buyer,
       s.month AS seller_month, b.month AS buyer_month,
       COALESCE(s.tx_amount, 0) AS seller_tx, COALESCE(b.tx_amount, 0) AS buyer_tx,
       COALESCE(s.pnl_usd, 0) AS seller_pnl_usd, COALESCE(b.pnl_usd, 0) AS buyer_pnl_usd,
       CASE WHEN s.ic_doc_id IS NULL OR b.ic_doc_id IS NULL THEN 'amount'
            WHEN s.month <> b.month THEN 'timing'
            WHEN s.tx_currency <> b.tx_currency OR s.tx_amount <> b.tx_amount THEN 'amount'
            ELSE 'fx' END AS classification
FROM (SELECT * FROM ic_doc_sides WHERE side = 'seller') s
FULL OUTER JOIN (SELECT * FROM ic_doc_sides WHERE side = 'buyer') b
    ON s.ic_doc_id = b.ic_doc_id;

-- Booking difference outstanding at each month-end: what the seller has booked minus what the
-- buyer has booked, in transaction (USD) terms. A timing difference returns to zero when the
-- buyer books the document; an amount difference stays until it is corrected.
CREATE OR REPLACE TABLE ic_booking_balance AS
SELECT d.buyer, c.month,
       CAST(SUM(CASE WHEN d.seller_month IS NOT NULL AND c.month >= d.seller_month
                     THEN d.seller_tx ELSE 0 END)
            - SUM(CASE WHEN d.buyer_month IS NOT NULL AND c.month >= d.buyer_month
                       THEN d.buyer_tx ELSE 0 END) AS DECIMAL(18, 2)) AS booking_usd
FROM ic_docs d
CROSS JOIN calendar c
GROUP BY d.buyer, c.month;

CREATE OR REPLACE TABLE ic_booking_flow AS
SELECT buyer, month,
       booking_usd - COALESCE(LAG(booking_usd) OVER (PARTITION BY buyer ORDER BY month), 0)
           AS flow_usd
FROM ic_booking_balance;

CREATE OR REPLACE TABLE ic_reconciliation AS
-- booking differences: one row per timing or amount document
SELECT COALESCE(d.seller_month, d.buyer_month) AS month, d.buyer AS entity,
       d.seller AS counterparty, d.ic_doc_id, d.kind, d.classification,
       CAST(d.seller_tx AS DECIMAL(38, 8)) AS seller_usd,
       CAST(CASE WHEN d.classification = 'timing' THEN 0 ELSE d.buyer_tx END AS DECIMAL(38, 8))
           AS buyer_usd,
       CAST(CASE WHEN d.classification = 'timing' THEN d.seller_tx
                 ELSE d.seller_tx - d.buyer_tx END AS DECIMAL(38, 8)) AS difference_usd,
       CASE WHEN d.classification = 'timing'
            THEN 'booked by buyer in ' || d.buyer_month
            ELSE 'transaction amounts differ' END AS note
FROM ic_docs d
WHERE d.classification IN ('timing', 'amount')
  AND (d.seller_tx - CASE WHEN d.classification = 'timing' THEN 0 ELSE d.buyer_tx END) <> 0
UNION ALL
-- FX part of each fee or interest document, in the month the buyer booked it
SELECT COALESCE(d.buyer_month, d.seller_month), d.buyer, d.seller, d.ic_doc_id, d.kind, 'fx',
       d.seller_pnl_usd, d.buyer_pnl_usd,
       CAST(d.seller_pnl_usd - d.buyer_pnl_usd
            - CASE WHEN d.classification = 'amount' THEN d.seller_tx - d.buyer_tx ELSE 0 END
            AS DECIMAL(38, 8)),
       'booked at spot, translated at average'
FROM ic_docs d
WHERE d.kind IN ('fee', 'interest')
UNION ALL
-- remeasurement of the buyer's USD balances at each month-end
SELECT t.month, t.entity, MIN(c.counterparty), 'REMEASUREMENT', 'remeasurement', 'fx',
       CAST(0 AS DECIMAL(38, 8)), CAST(SUM(t.usd_amount) AS DECIMAL(38, 8)),
       CAST(-SUM(t.usd_amount) AS DECIMAL(38, 8)), 'USD balance remeasured at closing rate'
FROM tb_translated t
LEFT JOIN coa_local c ON c.entity = t.entity AND c.local_account = t.local_account
WHERE t.group_account = 'IC_REMEAS_FX'
GROUP BY t.entity, t.month
HAVING SUM(t.usd_amount) <> 0;

CREATE OR REPLACE TABLE ic_fx_by_entity_month AS
SELECT entity, month, CAST(SUM(difference_usd) AS DECIMAL(38, 8)) AS fx_usd
FROM ic_reconciliation
WHERE classification = 'fx'
GROUP BY entity, month;
