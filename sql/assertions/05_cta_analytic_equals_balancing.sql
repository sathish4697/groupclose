-- Analytic CTA equals the balancing CTA within $0.01 for every entity and month, both as a
-- closing balance and as the month's movement.
SELECT entity, month, opening_usd, closing_usd AS analytic_usd, balancing_usd,
       closing_usd - balancing_usd AS balance_difference_usd,
       (closing_usd - opening_usd)
           - (balancing_usd - COALESCE(LAG(balancing_usd) OVER (
                 PARTITION BY entity ORDER BY idx), opening_usd)) AS movement_difference_usd
FROM cta_rollforward
QUALIFY ABS(closing_usd - balancing_usd) > 0.01
     OR ABS((closing_usd - opening_usd)
            - (balancing_usd - COALESCE(LAG(balancing_usd) OVER (
                  PARTITION BY entity ORDER BY idx), opening_usd))) > 0.01
ORDER BY entity, month;
