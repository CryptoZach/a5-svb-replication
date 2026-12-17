-- Authoritative on-chain cross-check: FDUSD DEX trade price vs USDT/USDC on 2025-04-02
-- Source: Dune Analytics dex.trades spellbook (normalized DEX trades, all chains)
-- Run 2026-07-11 for the A5 out-of-sample epilogue sourcing dispatch.
SELECT blockchain,
       MIN(price) AS min_price,
       APPROX_PERCENTILE(price, 0.01) AS p01_price,
       APPROX_PERCENTILE(price, 0.05) AS p05_price,
       COUNT(*) AS n_trades,
       SUM(amount_usd) AS total_usd
FROM (
  SELECT blockchain, amount_usd,
    CASE
      WHEN token_bought_symbol = 'FDUSD' THEN token_sold_amount / NULLIF(token_bought_amount,0)
      WHEN token_sold_symbol = 'FDUSD' THEN token_bought_amount / NULLIF(token_sold_amount,0)
    END AS price
  FROM dex.trades
  WHERE block_date = DATE '2025-04-02'
    AND ((token_bought_symbol = 'FDUSD' AND token_sold_symbol IN ('USDT','USDC'))
      OR (token_sold_symbol = 'FDUSD' AND token_bought_symbol IN ('USDT','USDC')))
) t
WHERE price BETWEEN 0.5 AND 1.5
GROUP BY blockchain
ORDER BY total_usd DESC
