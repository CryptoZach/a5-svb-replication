SELECT
    date_trunc('hour', block_time) AS hour,
    token_bought_symbol AS stablecoin,
    SUM(amount_usd) AS volume_usd,
    SUM(token_bought_amount * (amount_usd / NULLIF(token_bought_amount, 0)))
        / NULLIF(SUM(token_bought_amount), 0) AS vwap_usd,
    COUNT(*) AS trade_count
FROM dex.trades
WHERE block_time >= TIMESTAMP '2023-02-15'
  AND block_time < TIMESTAMP '2023-04-16'
  AND blockchain = 'ethereum'
  AND token_bought_symbol IN ('USDC', 'USDT', 'DAI', 'BUSD', 'FRAX', 'LUSD',
                               'MIM', 'TUSD', 'GUSD', 'USDP')
  AND amount_usd > 100
GROUP BY 1, 2
ORDER BY 1, 2