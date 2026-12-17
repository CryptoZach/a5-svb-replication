-- Q3 venue shares over the TS-SVB-01 population, by bought token, project, version. w = whole window, s = 2023-03-10 00:00 to 2023-03-14 00:00 UTC.
SELECT token_bought_symbol AS tok, project, version,
  SUM(amount_usd) AS w_usd, COUNT(*) AS w_n,
  SUM(IF(block_time >= TIMESTAMP '2023-03-10 00:00' AND block_time < TIMESTAMP '2023-03-14 00:00', amount_usd)) AS s_usd,
  COUNT_IF(block_time >= TIMESTAMP '2023-03-10 00:00' AND block_time < TIMESTAMP '2023-03-14 00:00') AS s_n
FROM dex.trades
WHERE block_time >= TIMESTAMP '2023-02-15' AND block_time < TIMESTAMP '2023-04-16' AND blockchain='ethereum'
  AND token_bought_symbol IN ('USDC','USDT','DAI','BUSD','FRAX','LUSD','MIM','TUSD','GUSD','USDP') AND amount_usd > 100
GROUP BY 1,2,3 ORDER BY 1, 4 DESC
