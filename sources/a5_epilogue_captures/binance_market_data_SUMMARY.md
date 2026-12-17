# FDUSD April 2025 depeg: authoritative primary market data

**Purpose**: authoritative primary-source confirmation of the FDUSD "$0.87" figure used in the A5 epilogue episode table, replacing the earlier news-account assertion.

## Source 1: Binance official market data archive (primary, checksum-verified)

**Provenance**: Binance public market-data archive `data.binance.vision`, spot 1-minute klines, symbol `FDUSDUSDT` (FDUSD priced in USDT; USDT held its peg through the window, so this reads as FDUSD in US dollars). Downloaded 2026-07-11. Each daily zip was SHA256-verified against Binance's own published `.CHECKSUM` file; all three days matched. Files retained in this directory (`FDUSDUSDT-1m-2025-04-0{1,2,3}.zip` plus `.CHECKSUM` and extracted `.csv`). Binance's live REST API is US-geo-blocked (HTTP 451); the static archive is the authoritative primary substitute.

**Computed intraday statistics (FDUSD/USDT on Binance):**

| Date (UTC) | Open | Close | Day high | Day LOW | Low timestamp | Minutes < 0.98 | < 0.95 | < 0.92 |
|---|---|---|---|---|---|---|---|---|
| 2025-04-01 | 0.9983 | 0.9983 | 0.9985 | 0.9982 | (stable) | 0 | 0 | 0 |
| 2025-04-02 | 0.9983 | 0.9860 | 0.9984 | **0.8726** | 15:53 UTC | 193 | 14 | 8 |
| 2025-04-03 | 0.9860 | 0.9944 | 0.9966 | 0.9840 | 01:14 UTC | 0 | 0 | 0 |

The single 1-minute trough candle (15:53 UTC, 2025-04-02): open 0.8860, high 0.8890, low **0.8726**, close 0.8806, volume 16,182,715 FDUSD. The deep excursion was brief: 8 minutes below 0.92 and 14 minutes below 0.95; the token closed the day at 0.986 and had substantially recovered by April 3. This confirms the "$0.87" figure precisely and quantifies the depeg as shallow-and-brief, consistent with redemption staying open.

## Source 2: on-chain DEX cross-check (Dune Analytics dex.trades)

**Provenance**: Dune `dex.trades` spellbook (normalized on-chain DEX trades), FDUSD vs USDT/USDC on block_date 2025-04-02, price filtered to [0.5, 1.5] to drop bad-decimal rows. SQL and raw JSON retained in `../dune_dex_data/`. Run 2026-07-11.

| Chain | Min price | 1st pct | 5th pct | Trades | Volume USD |
|---|---|---|---|---|---|
| BNB (PancakeSwap; FDUSD's core on-chain venue) | 0.8564 | 0.8909 | 0.9546 | 3,770 | $3.25M |
| Ethereum | 0.9798 | 0.9799 | 0.9800 | 239 | $1.49M |
| opBNB | 0.9894 | 0.9894 | 0.9896 | 311 | $4.8K |

The single-trade MIN on BNB (0.8564) is a thin-liquidity extreme; the 1st-percentile (0.8909) is the robust on-chain trough. Reading: FDUSD's depeg to roughly 0.86 to 0.89 was REAL and shared across its core venues (Binance CEX and BNB-chain DEX), NOT a single-venue oracle artifact. Deeper-liquidity Ethereum DEXs barely moved (about 0.98). This is the clean contrast with the October 2025 USDe case, where the deep print was Binance-oracle-specific and on-chain markets did not share it.

## Bottom line for the episode table

FDUSD intraday low is authoritatively **0.8726 on Binance (15:53 UTC 2025-04-02, checksum-verified)** and **about 0.86 to 0.89 on its main on-chain venue (BNB, Dune dex.trades)**. Aggregated trackers (CoinGecko, per the committed Decrypt capture) showed a shallower roughly 0.95 to 0.96 because they blend deeper-liquidity venues that barely moved. The depeg was a real cross-venue repricing but brief and self-curing, because redemption stayed open against stated Treasury-bill backing.

Em-dash and en-dash count: 0.
