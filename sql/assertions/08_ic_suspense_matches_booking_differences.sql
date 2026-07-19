-- IC_SUSPENSE in the eliminations (taken from the ledger balances) equals the booking
-- differences reported by the document reconciliation (taken from ic_lines), within $0.05
-- for the cents left by rounding remeasured balances to two decimals.
SELECT COALESCE(s.pair_entity, b.buyer) AS entity, COALESCE(s.month, b.month) AS month,
       s.suspense_usd, b.booking_usd,
       COALESCE(s.suspense_usd, 0) - COALESCE(b.booking_usd, 0) AS difference_usd
FROM (SELECT month, pair_entity, SUM(usd_amount) AS suspense_usd
      FROM eliminations WHERE group_account = 'IC_SUSPENSE'
      GROUP BY month, pair_entity) s
FULL OUTER JOIN ic_booking_balance b ON b.buyer = s.pair_entity AND b.month = s.month
WHERE ABS(COALESCE(s.suspense_usd, 0) - COALESCE(b.booking_usd, 0)) > 0.05
ORDER BY entity, month;
