# Dune validation pulls of 2026-12-17 (A5 v3.8)

Pulled from Dune's API on 2026-12-17 between 11:22 and 12:09 UTC by the program's spend-capped runner
(`scripts/dune_capped_run.py`, one execution per statement, the credit counter read before and after), for the v3.8
revision's data-lane checks (take-in rows S1 pair pr-a5-p1of1-astra-6, S2:005:20, S2:005:31 and S2:005:19). The SQL of every
execution is in `../../sql/dune_validation_2026-12-17/`. The tidy CSVs here were built from the raw execution results by the
pull's own scripts; the raw results, those scripts and the spend ledger stay with the program's evidence
(`handoff/evidence/a5_v38_followthrough_2026-12-17/dune/`, outside this archive). Read by `dex_price_validation.py` and
`flow_and_queue_checks.py`.

**Vintage.** Dune revises `dex.trades` after the fact. Re-pulled with the committed formula, the hourly panel's USDC, USDT and
DAI prices reproduce the 2026-03-31 capture (`svb_did_panel_hourly.csv`) within 0.005 in every hour and within 0.001 in all
but 6 of 4,320; trade counts and volumes differ in many hours. The minute series re-pulls 5,757 minutes and reproduces the
$0.890017 low. No headline estimate uses these pulls; they validate it.

| File | SQL | What it holds |
|---|---|---|
| `valuation_leg_by_token_day.csv` | `q1_c*_3tok.sql`, `q1_c*_7tok.sql` | per token and UTC day, February 15 to April 15, 2023: buy trades and their `amount_usd`, split by whether it equals the bought amount times Dune's minute price of the bought token only (`diag_bought_only_*`), of the sold token only (`diag_sold_only_*`), both within 0.1 percent (`diag_both_*`), or neither, over trades with both legs priced; with the committed-formula VWAP and the sold-leg VWAPs of the hourly re-pricing |
| `hourly_independent_legs.csv` | `q1c_c*_{usdc,usdt,dai}.sql` | per hour and token (USDC, USDT, DAI), February 15 00:00 to April 16 00:00 UTC: `vwap_majors_sold_leg` = SUM(sold amount x Dune's minute price of the sold token) / SUM(bought amount) over buys whose sold token is WETH, WBTC, wstETH or stETH, with `maj_n` trades; `vwap_majors_bought_leg_same_trades`, the committed valuation on those same trades; `ns_median_ratio`, the median over trades with a priced sold leg outside the ten panel tokens of sold value per unit bought, with `ns_n_priced` trades |
| `minute_independent_legs.csv` | `q2b_series.sql` (lows: `q2b_lows.sql`) | the same three measures per minute for USDC, March 10 00:00 to March 14 00:00 UTC |
| `minute_usdt_at_par.csv` | `q2_minute.sql` | per minute for USDC, March 10 to 13: the committed formula re-pulled, and USDC bought with USDT valued at $1 per USDT (`vwap_usdt_at_par`, `usdt_n` trades) |
| `coverage_by_day.csv` | `q1_c*_3tok.sql` | per token and day: the share of buy trades and buy volume whose sold token is outside the panel (all, and priced), and whose sold token is USDT |
| `venue_shares.csv` | `q3_venues.sql` | buy volume (`amount_usd`) and trades by token, project and version, for the whole window (`w_`) and March 10 00:00 to March 14 00:00 UTC (`s_`) |
| `curve_3pool_by_event_type.csv` | `q4_3pool_events.sql` | every USDC, USDT and DAI transfer to or from the 3pool, 0xbEbc44782C7dB0a1A60Cb6fe97d0b483032FF1c7, from March 10 00:00 to March 13 01:00 UTC, grouped by the pool events its transaction emits (from `ethereum.logs`), token units in and out |
| `queue_senders_complete_logs.csv` | `q5b_senders_by_day.sql` (definitions from `q7691255_saved.sql`) | USDC transfers into the three burn wallets and the two PSM addresses of saved query 7691255, March 1 to 17, transfers from the zero address (mints) excluded: per day and for March 3 to 6 (`base`) and March 10 to 13 (`stress`), distinct senders, value, top-5 and top-10 values, and senders and value at or above $25,177, $100,000 and $1,000,000 |

Written with: Claude Code pid 217603 (claude-opus-5-5, linux192); the pulls by its Sonnet subagent.
