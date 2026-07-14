-- Cumulative translation adjustment, computed twice.
-- Balancing figure: whatever makes the translated trial balance sum to zero.
-- Analytic:   CTA movement = opening net assets x (closing - prior closing)
--                          + net income x (closing - average)
--                          - dividends x (closing - spot)          [all in local currency]
-- Credit-positive (equity-natural) amounts throughout.

CREATE OR REPLACE TABLE cta_balancing AS
SELECT entity, month, CAST(SUM(usd_amount) AS DECIMAL(38, 8)) AS cta_usd
FROM tb_translated
GROUP BY entity, month;

CREATE OR REPLACE TABLE cta_inputs AS
SELECT t.entity, t.month, c.idx,
       CAST(SUM(CASE WHEN t.account_type IN ('asset', 'liability') THEN t.lc_amount ELSE 0 END)
            AS DECIMAL(18, 2)) AS net_assets_lc,
       CAST(-SUM(CASE WHEN t.account_type IN ('revenue', 'expense') THEN t.lc_amount ELSE 0 END)
            AS DECIMAL(18, 2)) AS net_income_lc
FROM tb_mapped t
JOIN calendar c ON c.month = t.month
GROUP BY t.entity, t.month, c.idx;

CREATE OR REPLACE TABLE cta_components AS
WITH base AS (
    SELECT i.entity, i.month, i.idx, i.net_income_lc,
           COALESCE(LAG(i.net_assets_lc) OVER (PARTITION BY i.entity ORDER BY i.idx),
                    CAST(o.share_capital_lc + o.retained_earnings_lc AS DECIMAL(18, 2)))
               AS opening_net_assets_lc,
           r.closing_rate, r.average_rate, r.prev_closing_rate,
           CAST(COALESCE(d.div_lc, 0) AS DECIMAL(18, 2)) AS div_lc,
           CAST(COALESCE(d.div_usd, 0) AS DECIMAL(24, 8)) AS div_usd,
           o.cta_usd AS opening_cta_usd
    FROM cta_inputs i
    JOIN opening_equity o ON o.entity = i.entity
    JOIN entity_rates r ON r.entity = i.entity AND r.month = i.month
    LEFT JOIN dividend_translation d ON d.entity = i.entity AND d.month = i.month
)
SELECT entity, month, idx, opening_cta_usd, opening_net_assets_lc, net_income_lc, div_lc,
       CAST(opening_net_assets_lc * CAST(closing_rate - prev_closing_rate AS DECIMAL(18, 6))
            AS DECIMAL(38, 8)) AS net_asset_effect,
       CAST(net_income_lc * CAST(closing_rate - average_rate AS DECIMAL(18, 6))
            AS DECIMAL(38, 8)) AS income_effect,
       CAST(-(div_lc * closing_rate - div_usd) AS DECIMAL(38, 8)) AS dividend_effect
FROM base;

CREATE OR REPLACE TABLE cta_rollforward AS
WITH cum AS (
    SELECT *, net_asset_effect + income_effect + dividend_effect AS movement,
           opening_cta_usd + SUM(net_asset_effect + income_effect + dividend_effect)
               OVER (PARTITION BY entity ORDER BY idx) AS closing_usd
    FROM cta_components
)
SELECT c.entity, c.month, c.idx,
       COALESCE(LAG(c.closing_usd) OVER (PARTITION BY c.entity ORDER BY c.idx),
                c.opening_cta_usd) AS opening_usd,
       c.net_asset_effect, c.income_effect, c.dividend_effect, c.movement,
       c.closing_usd,
       b.cta_usd AS balancing_usd,
       c.closing_usd - b.cta_usd AS difference_usd
FROM cum c
JOIN cta_balancing b ON b.entity = c.entity AND b.month = c.month;
