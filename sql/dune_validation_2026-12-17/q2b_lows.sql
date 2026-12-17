-- Q2b: USDC minute grain, 2023-03-10 00:00 to 2023-03-14 00:00. Returns only the 12 lowest minutes per measure and trade-count floor (rows are billed).
WITH t AS (
  SELECT date_trunc('minute', block_time) AS m, token_bought_amount AS b, token_sold_amount AS s, amount_usd AS usd, token_sold_address AS sa
  FROM dex.trades
  WHERE block_time >= TIMESTAMP '2023-03-10 00:00' AND block_time < TIMESTAMP '2023-03-14 00:00' AND blockchain='ethereum'
    AND token_bought_symbol='USDC' AND amount_usd > 100
), p AS (
  SELECT minute, contract_address, price FROM prices.usd
  WHERE blockchain='ethereum' AND minute >= TIMESTAMP '2023-03-10 00:00' AND minute < TIMESTAMP '2023-03-14 00:00'
), j AS (
  SELECT t.*, ps.price AS psp,
   t.sa IN (0xA0b86991c6218b36c1d19D4a2e9Eb0cE3606eB48,0xdAC17F958D2ee523a2206206994597C13D831ec7,0x6B175474E89094C44Da98b954EedeAC495271d0F,0x4Fabb145d64652a948d72533023f6E7A623C7C53,0x853d955aCEf822Db058eb8505911ED77F175b99e,0x5f98805A4E8be255a32880FDeC7F6728C6568bA0,0x99D8a9C45b2ecA8864373A26D1459e3Dff1e17F3,0x0000000000085d4780B73119b644AE5ecd22b376,0x056Fd409E1d7A124BD7017459dFEa2F387b6d5Cd,0x8E870D67F660D95d5be530380D0eC0bd388289E1) AS sold_is_panel,
   t.sa IN (0xC02aaA39b223FE8D0A0e5C4F27eAD9083C756Cc2,0x2260FAC5E5542a773Aa44fBCfeDf7C193bc2C599,0x7f39C581F595B53c5cb19bD0b3f8dA6c935E2Ca0,0xae7ab96520DE3A18E5e111B5EaAb095312D7fE84) AS sold_is_major
  FROM t LEFT JOIN p ps ON ps.minute = t.m AND ps.contract_address = t.sa
), m AS (
  SELECT m AS minute,
    COUNT_IF(sold_is_major AND psp IS NOT NULL) AS maj_n, SUM(IF(sold_is_major AND psp IS NOT NULL, b)) AS maj_sum_bought,
    SUM(IF(sold_is_major AND psp IS NOT NULL, s*psp)) AS maj_sold_value, SUM(IF(sold_is_major AND psp IS NOT NULL, usd)) AS maj_amount_usd,
    COUNT_IF(NOT sold_is_panel AND psp IS NOT NULL) AS ns_n, approx_percentile(IF(NOT sold_is_panel AND psp IS NOT NULL AND b > 0, s*psp/b), 0.5) AS med,
    COUNT(*) AS n_all, SUM(usd) AS usd_all, SUM(b) AS b_all
  FROM j GROUP BY 1
)
SELECT 'majors_n5' AS measure, minute, maj_n AS n, maj_sold_value/maj_sum_bought AS value, maj_sum_bought AS bought, maj_amount_usd/maj_sum_bought AS bought_leg_same FROM (SELECT * FROM m WHERE maj_n >= 5 ORDER BY maj_sold_value/maj_sum_bought LIMIT 12)
UNION ALL
SELECT 'majors_n10', minute, maj_n, maj_sold_value/maj_sum_bought, maj_sum_bought, maj_amount_usd/maj_sum_bought FROM (SELECT * FROM m WHERE maj_n >= 10 ORDER BY maj_sold_value/maj_sum_bought LIMIT 12)
UNION ALL
SELECT 'median_n5', minute, ns_n, med, b_all, NULL FROM (SELECT * FROM m WHERE ns_n >= 5 ORDER BY med LIMIT 12)
UNION ALL
SELECT 'median_n10', minute, ns_n, med, b_all, NULL FROM (SELECT * FROM m WHERE ns_n >= 10 ORDER BY med LIMIT 12)
UNION ALL
SELECT 'committed_n5', minute, n_all, usd_all/b_all, b_all, NULL FROM (SELECT * FROM m WHERE n_all >= 5 ORDER BY usd_all/b_all LIMIT 12)
UNION ALL
SELECT 'committed_n10', minute, n_all, usd_all/b_all, b_all, NULL FROM (SELECT * FROM m WHERE n_all >= 10 ORDER BY usd_all/b_all LIMIT 12)
