SELECT
    date_trunc('minute', block_time) AS minute,
    SUM(amount_usd) AS volume_usd,
    SUM(token_bought_amount * (amount_usd / NULLIF(token_bought_amount, 0)))
        / NULLIF(SUM(token_bought_amount), 0) AS vwap_usd,
    COUNT(*) AS trade_count
FROM dex.trades
WHERE block_time >= TIMESTAMP '2023-03-10 00:00'
  AND block_time < TIMESTAMP '2023-03-14 00:00'
  AND blockchain = 'ethereum'
  AND token_bought_symbol = 'USDC'
  AND amount_usd > 100
GROUP BY 1
ORDER BY 1