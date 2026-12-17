# A5 SVB Replication Panel: Variable Definitions

Data dictionary for the five CSVs in this directory. Paper: "Anatomy of a Stablecoin Run: Reserve Exposure, Impaired Arbitrage, and Code-Level Contagion in the March 2023 USDC Depeg" (A5; the v3 reframe of the former "Did Reserve Concentration Cause Stablecoin Fragility?"; manuscript of record `../../PAPER.md`).

**Event anchors (UTC):**

- Event hour 0: 2023-03-10 21:00 UTC (the market-onset bin, when USDC begins persistent sub-par trading; California closed SVB at 16:15 UTC that day and the FDIC release was archived by 16:46 UTC; sources in `../sources/svb_timeline_2023-03/`).
- FDIC backstop: 2023-03-12 22:00 UTC = event hour +49 (the joint Treasury/Fed/FDIC announcement, ~22:15 UTC, falls in the 22:00 hourly bin). All analysis scripts use this anchor. An earlier vintage used 23:00 UTC; see the `post_fdic` SUPERSEDED note below.

**Venue scope for all DEX-derived series:** Ethereum mainnet, every venue in Dune `dex.trades` (the saved queries apply no venue filter; Uniswap v3 and Curve are the principal venues), trades below $100 excluded (dust filter).

## svb_did_panel_hourly.csv (10,091 rows; 10 tokens x hourly, 2023-02-15 00:00 to 2023-04-15 23:00 UTC)

Tokens: BUSD, DAI, FRAX, GUSD, LUSD, MIM, TUSD, USDC, USDP, USDT. **Artifact rows (noted 2026-10-16):** besides the USDC rows below $0.80, the eight-token panel carries 37 hourly VWAPs more than 20 percent from par (DAI 31, between $0.0008 and $0.78 from 2023-02-15 to 2023-03-05; USDP 3; TUSD 1; BUSD 2, including $12.56 at event hour +28, the only one inside the +/-72 hour window), plus 38 DAI pre-event hours between $0.80 and $0.98 from 2023-02-25 to 2023-03-07. Rows are retained for byte-stability; `../control_peg_contagion.py` applies the artifact screen the manuscript reports. The analysis scripts drop MIM and LUSD everywhere; the preferred DiD sample additionally drops BUSD (Paxos-confounded) and applies the USDC `price < 0.80` outlier filter and the +/-72 hour window around event hour 0 (N = 860).

| # | Column | Definition | Source |
|---|---|---|---|
| 1 | timestamp | Hour start, UTC (naive) | Dune query 6929860 |
| 2 | token | Ticker (10 tokens above) | Assignment |
| 3 | volume_usd | Hourly DEX trade volume, USD | Dune `dex.trades` |
| 4 | price | Hourly volume-weighted average DEX price, USD | Dune `dex.trades` |
| 5 | trade_count | Trades in the hour (post dust filter) | Dune `dex.trades` |
| 6 | depeg_pct | (price - 1.00) x 100 | Derived |
| 7 | abs_depeg | abs(depeg_pct) | Derived |
| 8 | log_volume | log(1 + volume_usd) | Derived |
| 9 | treated | 1 if token == USDC | Assignment |
| 10 | usdc_dependent | 1 if the token's peg mechanism depends on USDC reserves: DAI or FRAX. NOTE: the committed column also carries 1 for MIM (superseded coding); every estimate that reads this column drops MIM first, and the sensitivity rows that restore MIM (Table A4 rows G and H, `../lusd_mim_robustness.py`) read only the USDC treatment indicator, so the discrepancy never enters any estimate. Column retained as-is for byte-stability of the committed panel. Since v3.6 (2026-10-16), manuscript Table 5 also reports a PSM-complete coding that sets GUSD and USDP to 1, because MakerDAO's pre-event USDP and GUSD peg stability modules exchanged them for DAI at par; that coding is built in `../control_peg_contagion.py`, and this column is unchanged. | Code review |
| 11 | usdc_exposure_pct | As committed: share of the token's liabilities backed by USDC (USDC 1.000 by convention, FRAX 0.900 approximate, all others 0). The variable the manuscript reports (Table A1, since 2026-12-17) codes dependence on USDC on three bases, so it is not one balance-sheet quantity: USDC's 1 is a convention, FRAX's 0.92 a conversion rule, DAI's 0.383 a holdings share. **MIM's committed 0.300 is an unsourced approximation that no analysis reads** (every analysis that reads this column drops MIM first; the sensitivity rows that restore MIM, Table A4 rows G and H, do not read it); since 2026-10-31 the manuscript reports MIM's exposure as not measured. FRAX's committed 0.900 is SUPERSEDED as well (it had no producer): `../frax_usdc_exposure_svb.py` (2026-10-31) reads FRAX's collateral at the same block from archive-node state and records that a USDC share on DAI's basis cannot be read there, so since 2026-11-02 (author decision RULE-SHARE, handoff/decisions/a5-v37-frax-exposure-which-value-table-a6-prints.md) the analysis scripts read FRAX's exposure as the protocol's collateral ratio at that block, 0.920, the share of a FRAX mint or redemption settled in collateral that its mint-and-redeem pool held as USDC: a conversion rule, not a balance-sheet share (the output also gives the readable bounds, 0.0165 and at most 0.5438). **DAI's committed value 0.329 is SUPERSEDED** (it had no producer): since v3.7 the analysis scripts read DAI's exposure, 0.383, from the archive-node producer, defined as USDC.balanceOf(MCD_JOIN_PSM_USDC_A) / Vat.debt() at block 16786062 (20:59:59 UTC), the last block before the hour of SVB's March 8, 2023 announcement. Column retained as-is for byte-stability of the committed panel. | `../dai_psm_svb_state.py` (output `../dai_psm_svb_state.json`; two archive endpoints) |
| 12 | clii | Control Layer Intensity Index score; populated for four tokens only (USDC 0.92, BUSD 0.88, USDT 0.52, DAI 0.15; NaN for the other six) | Zukowski (2026a) |
| 13 | post | 1 if timestamp >= 2023-03-10 21:00 UTC | Event time |
| 14 | post_fdic | **SUPERSEDED.** 1 if timestamp >= 2023-03-12 **23:00** UTC, the old FDIC anchor vintage. The analysis scripts do NOT use this column; they recompute the indicator from the corrected 22:00 UTC (+49) anchor. Column retained for byte-stability of the committed panel. | Event time (old vintage) |
| 15 | did | treated x post (baked-in; the scripts recompute the interaction in-formula) | Derived |
| 16 | hours_from_event | Integer hours from 2023-03-10 21:00 UTC (negative = pre-event) | Event time |
| 17 | hours_binned | Binned event time. Rule, exactly as consumed by `master_analysis.py`: identical to `hours_from_event` inside [-72, +72] and clipped to the endpoints outside, i.e. `hours_binned = min(max(hours_from_event, -72), +72)`. Within the +/-72h estimation window the clip never binds, so each bin is one hour; the event study estimates one treated-interaction coefficient per bin with bin -1 omitted as the reference. | Derived |
| 18 | merge_date | Calendar date key used to join the daily macro series | Derived |
| 19 | DFF | Federal Funds Effective Rate (percent; daily, joined on merge_date). **Collected but unused by the analysis scripts.** | FRED |
| 20 | DGS2 | 2-year Treasury constant-maturity yield (percent). **Collected but unused by the analysis scripts.** | FRED / U.S. Treasury |
| 21 | DGS10 | 10-year Treasury constant-maturity yield (percent). **Collected but unused by the analysis scripts.** | FRED / U.S. Treasury |
| 22 | SOFR | Secured Overnight Financing Rate (percent; produced by the New York Fed). **Collected but unused by the analysis scripts.** | FRED / NY Fed |
| 23 | RRPONTSYD | Overnight reverse repurchase agreements, Treasury sold (USD billions). **Collected but unused by the analysis scripts.** | FRED / NY Fed |
| 24 | yield_spread | DGS2 - DFF (percentage points). **Collected but unused by the analysis scripts.** | Derived (FRED) |
| 25 | supply_usd | Token total supply, USD | On-chain |
| 26 | log_supply | log(supply_usd) | Derived |
| 27 | token_id | Integer token code 0-9 (alphabetical: BUSD=0 ... USDT=9) | Derived |

## gateway_flows_hourly.csv (575 rows; hourly, 2023-03-09 to 2023-03-14 UTC)

Issuer/exchange gateway USDC flows. Source: Dune query 6929879 (TS-SVB-06).

| Column | Definition |
|---|---|
| hour | Hour start, UTC |
| gateway | `circle` (issuer primary market) or `binance` (exchange gateway). The analysis (Figure 5a; `master_analysis.py` section 5) uses `circle` only |
| direction | `inflow` (mint side) or `outflow` (redeem side) |
| volume_usd | Hourly gateway volume, USD |
| tx_count | Transactions in the hour |

## dai_psm_daily.csv (88 rows; daily, 2023-02-01 to 2023-04-29)

MakerDAO Peg Stability Module daily USDC flows. Source: Dune query 6929874 (TS-SVB-04).

| Column | Definition |
|---|---|
| day | Calendar day (UTC) |
| usdc_inflow | USDC pushed INTO the PSM, USD |
| usdc_outflow | USDC withdrawn from the PSM, USD |
| net_change | usdc_inflow - usdc_outflow (positive = USDC absorbed by the PSM) |

## curve_3pool_hourly.csv (860 rows; hourly x token, 2023-03-08 to 2023-03-19 UTC)

Curve 3pool (DAI/USDC/USDT) per-token flows. Source: Dune query 6929872 (TS-SVB-03).

| Column | Definition |
|---|---|
| hour | Hour start, UTC |
| token | DAI, USDC, or USDT |
| pool_inflow | Token deposited into the pool in the hour, USD |
| pool_outflow | Token withdrawn from the pool in the hour, USD |
| tx_count | Transactions in the hour |

## usdc_minute_vwap.csv (5,757 rows; minute, 2023-03-10 00:00 to 2023-03-13 23:59 UTC)

Minute-level USDC DEX VWAP for the FDIC-announcement minute study. Source: Dune query 6929862 (TS-SVB-02).

| Column | Definition |
|---|---|
| minute | Minute start, UTC |
| volume_usd | Minute DEX volume, USD |
| vwap_usd | Minute volume-weighted average price, USD |
| trade_count | Trades in the minute |

## usdc_mint_burn_daily.csv (added 2026-06-10; weekend-baseline series)

Daily USDC primary-market mint and burn on Ethereum mainnet, measured as ERC-20 transfers from and to the zero address on the FiatTokenV2 proxy (0xA0b86991c6218b36c1d19D4a2e9Eb0cE3606eB48), UTC days, 2023-02-10 through 2023-03-14. Source: Dune query 7689331 (2026-06-10 pull). Ethereum mainnet only; excludes other issuance chains and Circle's banking-rail wire totals, so levels are not comparable to gateway_flows_hourly.csv (gateway-wallet flow volumes) or to Circle's disclosed banking-rail throughput.

| Column | Definition |
|---|---|
| `date` | UTC day |
| `mint_usd` | Sum of transfers FROM the zero address (issuance), USD |
| `burn_usd` | Sum of transfers TO the zero address (redemption burn), USD |
| `total_usd` | mint_usd + burn_usd |

Feeds Figure 5a and the weekend-baseline normalization in Section 6.4 (prior-weekend Sunday/Friday ratios 8.3 / 21.1 / 9.7 percent; crisis Sunday 6.9 percent; crisis Saturday burn $1.36B vs prior-Saturday max $87M; crisis Sunday mint $19M vs burn $183M).

## issuer_exposure_2026-06-10.json and microdata/ (added 2026-06-10; Phase D)

`issuer_exposure_2026-06-10.json`: per-issuer March 2023 failed-bank exposure (SVB, Signature, Silvergate) with each cell's source and confidence grade, a URL and date where its source gives one (one cell, TrueUSD's Silvergate zero, has no source); feeds manuscript Table A5 and signature_robustness.py's drop classifications (TUSD dropped; USDP dropped in Spec B).

`microdata/q7691255_erc20_micro_raw.json`: USDC zero-address burn initiators, senders into the Circle burn wallet (redemption queue; stress Mar 10-13 vs baseline Mar 3-6), and senders into the MakerDAO PSM gem join; Dune query 7691255. `microdata/q7691262_dex_discount_raw.json`: sub-$0.97 USDC DEX buys Mar 11-13, top-50 takers; Dune query 7691262. `microdata/summary_a_b.json` and `microdata/d5_findings_summary.json`: derived concentration summaries feeding manuscript Table A4. Caveats per the Table A4 notes: DEX-only visibility; router/aggregator takers; current-vintage labels.
