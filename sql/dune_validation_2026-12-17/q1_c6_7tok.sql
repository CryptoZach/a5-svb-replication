-- Q1 hourly re-pricing. Population = TS-SVB-01 (dex.trades, ethereum, amount_usd > 100, bought symbol in panel). Window/tokens substituted.
WITH t AS (
  SELECT block_time, date_trunc('hour', block_time) AS h, date_trunc('day', block_time) AS d,
         date_trunc('minute', block_time) AS m, token_bought_symbol AS tok,
         token_bought_amount AS b, token_sold_amount AS s, amount_usd AS usd,
         token_bought_address AS ba, token_sold_address AS sa
  FROM dex.trades
  WHERE block_time >= TIMESTAMP '2023-04-06 00:00' AND block_time < TIMESTAMP '2023-04-16 00:00'
    AND blockchain = 'ethereum'
    AND token_bought_symbol IN ('BUSD','FRAX','LUSD','MIM','TUSD','GUSD','USDP')
    AND amount_usd > 100
), p AS (
  SELECT minute, contract_address, price FROM prices.usd
  WHERE blockchain = 'ethereum' AND minute >= TIMESTAMP '2023-04-06 00:00' AND minute < TIMESTAMP '2023-04-16 00:00'
), j AS (
  SELECT t.*, pb.price AS pbp, ps.price AS psp,
    t.sa IN (0xA0b86991c6218b36c1d19D4a2e9Eb0cE3606eB48,0xdAC17F958D2ee523a2206206994597C13D831ec7,0x6B175474E89094C44Da98b954EedeAC495271d0F,0x4Fabb145d64652a948d72533023f6E7A623C7C53,0x853d955aCEf822Db058eb8505911ED77F175b99e,0x5f98805A4E8be255a32880FDeC7F6728C6568bA0,0x99D8a9C45b2ecA8864373A26D1459e3Dff1e17F3,0x0000000000085d4780B73119b644AE5ecd22b376,0x056Fd409E1d7A124BD7017459dFEa2F387b6d5Cd,0x8E870D67F660D95d5be530380D0eC0bd388289E1) AS sold_is_panel,
    t.sa = 0xdAC17F958D2ee523a2206206994597C13D831ec7 AS sold_is_usdt
  FROM t
  LEFT JOIN p pb ON pb.minute = t.m AND pb.contract_address = t.ba
  LEFT JOIN p ps ON ps.minute = t.m AND ps.contract_address = t.sa
)
SELECT CASE WHEN GROUPING(h)=0 THEN 'hour' ELSE 'day' END AS grain,
  h AS hour, d AS day, tok,
  SUM(usd) AS volume_usd, SUM(b) AS sum_bought, COUNT(*) AS trade_count,
  -- (a) non-panel sold leg
  COUNT_IF(NOT sold_is_panel) AS ns_n,
  SUM(IF(NOT sold_is_panel, b)) AS ns_sum_bought,
  SUM(IF(NOT sold_is_panel, usd)) AS ns_amount_usd,
  COUNT_IF(NOT sold_is_panel AND psp IS NOT NULL) AS ns_n_priced,
  SUM(IF(NOT sold_is_panel AND psp IS NOT NULL, b)) AS ns_priced_sum_bought,
  SUM(IF(NOT sold_is_panel AND psp IS NOT NULL, usd)) AS ns_priced_amount_usd,
  SUM(IF(NOT sold_is_panel AND psp IS NOT NULL, s * psp)) AS ns_priced_sold_value,
  -- (b) USDT sold leg at par
  COUNT_IF(sold_is_usdt) AS usdt_n, SUM(IF(sold_is_usdt, b)) AS usdt_sum_bought,
  SUM(IF(sold_is_usdt, s)) AS usdt_sum_sold, SUM(IF(sold_is_usdt, usd)) AS usdt_amount_usd,
  -- (c) valuation-leg diagnostic (trades with both prices present)
  COUNT_IF(pbp IS NULL) AS pb_missing_n, COUNT_IF(psp IS NULL) AS ps_missing_n,
  COUNT_IF(pbp IS NOT NULL AND psp IS NOT NULL AND abs(usd-b*pbp)<=0.001*usd AND NOT abs(usd-s*psp)<=0.001*usd) AS diag_bought_only_n,
  COUNT_IF(pbp IS NOT NULL AND psp IS NOT NULL AND abs(usd-s*psp)<=0.001*usd AND NOT abs(usd-b*pbp)<=0.001*usd) AS diag_sold_only_n,
  COUNT_IF(pbp IS NOT NULL AND psp IS NOT NULL AND abs(usd-b*pbp)<=0.001*usd AND abs(usd-s*psp)<=0.001*usd) AS diag_both_n,
  COUNT_IF(pbp IS NOT NULL AND psp IS NOT NULL AND NOT abs(usd-b*pbp)<=0.001*usd AND NOT abs(usd-s*psp)<=0.001*usd) AS diag_neither_n,
  SUM(IF(pbp IS NOT NULL AND psp IS NOT NULL AND abs(usd-b*pbp)<=0.001*usd AND NOT abs(usd-s*psp)<=0.001*usd, usd)) AS diag_bought_only_usd,
  SUM(IF(pbp IS NOT NULL AND psp IS NOT NULL AND abs(usd-s*psp)<=0.001*usd AND NOT abs(usd-b*pbp)<=0.001*usd, usd)) AS diag_sold_only_usd,
  SUM(IF(pbp IS NOT NULL AND psp IS NOT NULL AND abs(usd-b*pbp)<=0.001*usd AND abs(usd-s*psp)<=0.001*usd, usd)) AS diag_both_usd,
  SUM(IF(pbp IS NOT NULL AND psp IS NOT NULL AND NOT abs(usd-b*pbp)<=0.001*usd AND NOT abs(usd-s*psp)<=0.001*usd, usd)) AS diag_neither_usd
FROM j
GROUP BY GROUPING SETS ((h, d, tok), (d, tok))
ORDER BY 1, 2, 4
