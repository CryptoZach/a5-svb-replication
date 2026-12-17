# Notes on A5 out-of-sample epilogue source captures (post-2023 depeg episodes)

**Source:** multiple (see per-file table below); acquired for the A5 epilogue sourcing dispatch
**Found:** 2026-07-11
**Suspected tier:** tier_3 or reference_records (contemporaneous news accounts of market episodes; would be cited only if the A5 v3.6 epilogue folds in)
**Suspected category:** A5 episode comparanda (post-March-2023 stablecoin stress episodes)

## Why interesting

These are the retention-first source captures backing the A5 out-of-sample epilogue recommendation. They document post-March-2023 stablecoin stress episodes (FDUSD Apr 2025, USD0++ Jan 2025, USDe Oct 2025, USDR Oct 2023, plus TUSD context) screened against A5's three-stage anatomy. The finding: no episode reproduces the full SVB anatomy, but several reproduce a single stage in isolation. Full analysis, episode table, drafted paragraph, and recommendation are in the committed handoff-back.

## Handoff-back (read this first)

`handoff/archived/handoff_backs/a5_epilogue_sourcing_handoff_back_to_canonical.md`

## Cross-references

- Supports a candidate A5 v3.6 epilogue at `research_content/papers/A5_svb_causal/PAPER.md` Section 8.2.
- Do not add READING_LIST / CROSS_REFERENCE_MAP rows unless and until the v3.6 epilogue folds in (per the handoff-back Section 6).

## Per-file provenance

| File | Publisher, date | URL |
|---|---|---|
| fdusd_moneytransmitterlaw_2025-04-04.html | Money Transmitter Law, 2025-04-04 | https://moneytransmitterlaw.com/2025-04-04-first-digital-redeems-26m-after-fdusd-depeg-dismisses-sun-insolvency-claims/ |
| fdusd_decrypt_2025-04-02.html | Decrypt, 2025-04-02 | https://decrypt.co/312984/fdusd-stablecoin-loses-dollar-peg-justin-sun |
| fdusd_dailyhodl_2025-04-02.html | The Daily Hodl, 2025-04-02 | https://dailyhodl.com/2025/04/02/first-digital-usd-fdusd-depegs-after-justin-sun-alleges-firm-is-insolvent-and-not-fulfilling-redemptions/ |
| fdusd_cointelegraph_2025-04-02.html | Cointelegraph, 2025-04-02 | https://cointelegraph.com/news/fdusd-depegs-following-claims-justin-sun |
| usd0pp_coindesk_2025-01-10.html | CoinDesk, 2025-01-10 | https://www.coindesk.com/markets/2025/01/10/red-hot-de-fi-platform-usual-faces-backlash-as-protocol-update-triggers-sell-off |
| usde_coindesk_2025-10-13.html | CoinDesk, 2025-10-13 | https://www.coindesk.com/markets/2025/10/13/no-ethena-s-usde-didn-t-de-peg |
| crypto_crash_coindesk_research_2025-10.html | CoinDesk Research, 2025-10 | https://www.coindesk.com/research/market-spotlight-the-19-billion-liquidation-that-shook-crypto |
| usdr_coindesk_2023-10-11.html | CoinDesk, 2023-10-11 | https://www.coindesk.com/markets/2023/10/11/real-estate-backed-stablecoin-usdr-de-pegs-after-treasury-was-drained-of-liquid-assets |
| coingecko_state_of_stablecoins_2024.pdf | CoinGecko, 2024 | https://assets.coingecko.com/reports/2024/CoinGecko-State-of-Stablecoins-2024.pdf |

## Authoritative price-data subfolders (added 2026-07-11, author request)

- `binance_market_data/`: Binance `data.binance.vision` FDUSDUSDT 1-minute klines (2025-04-01 to 03), SHA256 checksum-verified against Binance's own `.CHECKSUM` files. Confirms the FDUSD intraday low of 0.8726 at 15:53 UTC on 2025-04-02. See its `SUMMARY.md` for computed statistics and provenance.
- `dune_dex_data/`: Dune `dex.trades` FDUSD DEX-price SQL and raw JSON result for 2025-04-02 (on-chain cross-check; BNB min about 0.856, 1st-percentile 0.89).

## What ships in this archive folder (added 2026-12-17)

The table above is the corpus note's full list. This folder ships the captures PAPER.md Section 8.2 cites, plus the
on-chain query behind its FDUSD range:

- `fdusd_decrypt_2025-04-02.html` (Decrypt 2025), `usd0pp_coindesk_2025-01-10.html` (CoinDesk 2025a),
  `usde_coindesk_2025-10-13.html` (CoinDesk 2025b) and `usdr_coindesk_2023-10-11.html` (screened, not cited).
- `fdusd_moneytransmitterlaw_2025-04-04.html` (Money Transmitter Law 2025: about $25.8 million of FDUSD redemptions
  honored per Etherscan, and the issuer's April 3 statement that it continued to process redemptions), added
  2026-12-17 when Section 8.2 began citing it for redemption staying open.
- `dune_dex_data/fdusd_dex_price_2025-04-02.sql` and `_result.json`: the Dune `dex.trades` query and result behind
  "$0.86 to $0.89 on BNB Chain decentralized exchanges" (BNB Chain lowest trade 0.8564, first percentile 0.8908,
  3,770 trades), added 2026-12-17.

- `episode_screen.md`: the screened candidates (FDUSD, USD0++, USDe, USDR, TUSD, and the BUSD contrast) with their
  trigger, redemption state and disposition, copied verbatim from Section 2 of the epilogue handoff-back named above,
  added 2026-12-17 (v3.8) so the Data and code availability statement can point at the screen behind Section 8.2.

The Binance FDUSDUSDT one-minute klines ship under `replication/data/fdusd_binance_1m_2025-04/`. The other captures
in the table (The Daily Hodl, Cointelegraph, the CoinDesk Research piece, the CoinGecko report) stay in the
cited-research corpus at `research_content/cited_research/Uncategorized_Reading_Additions/a5_epilogue_2026-07-11/`;
the paper does not cite them. Each copy here is byte-identical to its corpus file.

Em-dash / en-dash count: 0.
