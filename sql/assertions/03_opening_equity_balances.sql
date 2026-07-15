-- Opening net assets at the closing rate equal share capital + retained earnings + CTA in USD,
-- and opening share capital equals its local amount at the historical rate.
SELECT o.entity, 'opening balance sheet' AS test,
       (o.share_capital_lc + o.retained_earnings_lc) * r.closing_rate
           - o.share_capital_usd - o.retained_earnings_usd - o.cta_usd AS difference_usd
FROM opening_equity o
JOIN entity_rates r ON r.entity = o.entity AND r.idx = 1
WHERE ABS((o.share_capital_lc + o.retained_earnings_lc) * r.closing_rate
          - o.share_capital_usd - o.retained_earnings_usd - o.cta_usd) > 0.01
UNION ALL
SELECT o.entity, 'share capital at historical rate',
       o.share_capital_lc * r.historical_rate - o.share_capital_usd
FROM opening_equity o
JOIN entity_rates r ON r.entity = o.entity AND r.idx = 1
WHERE ABS(o.share_capital_lc * r.historical_rate - o.share_capital_usd) > 0.01
ORDER BY entity, test;
