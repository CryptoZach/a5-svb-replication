# A5 replication archive

Self-contained data + code for "Anatomy of a Stablecoin Run: Reserve Exposure, Impaired Arbitrage, and Code-Level Contagion in the March 2023 USDC Depeg" (manuscript of record: `../PAPER.md`; the former parallel `PAPER_v2_2026-06-08.md` was folded into `PAPER.md` and removed 2026-06-19; previously circulated under the working title "Did Reserve Concentration Cause Stablecoin Fragility?").

## Reproduction scope

**The Python scripts reproduce:** the headline preferred DiD (column D: -1.70, SE 0.659, descriptive cluster-t p = 0.0417, N = 860 on the committed panel), the within-USDC event-time path (of-record spec `i(hours_binned, treated, ref=-1) | token`; trough -9.77 at hour +10), the controlled same-hour calendar-placebo timing tests at the Circle disclosure and FDIC backstop, the structural-break Chow test at the backstop (+49), token randomization inference, the Conley-Taber few-treated-unit interval, the synthetic control with placebo permutation, the placebo-permutation event-path envelope, the Table 2 summary statistics, the mechanism series (Circle gateway, MakerDAO PSM, Curve 3pool, minute VWAP), and all eight figures.

**Frozen-panel outputs preserved, not re-run here:** the contagion, dose-response, CLII, and placebo TABLES were produced by `of_record_provenance/estimate_corrected.R` (2026-03-31 run) on the frozen 869-row panel and are preserved as CSVs under `of_record_provenance/` with the run log. They are of-record provenance. Since v3.6 (2026-10-16), `control_peg_contagion.py` reproduces the point estimates of the contagion, dose-response, CLII, and both cross-sectional placebo tables exactly on the committed panel (the full-panel CLII over the whole panel, the rest over the frozen window; standard errors to the reported precision), and shows that they rest on artifact prints: BUSD's single +1,155.7 percent hour drives the contagion, dose-response, and narrow-window CLII estimates, and 31 DAI hours below $0.80 between February 15 and March 5 drive the full-panel CLII, Table 6 column A, and the February 17 placebo. The manuscript keeps the frozen values in its notes and reports the BUSD-free and screened values beside them.

## Contents

- `data/` : the merged stablecoin-hour panel (`svb_did_panel_hourly.csv`) plus the mechanism layers (`usdc_minute_vwap.csv`, `dai_psm_daily.csv`, `gateway_flows_hourly.csv`, `curve_3pool_hourly.csv`, `usdc_mint_burn_daily.csv`); full data dictionary in `data/variable_definitions.md`.
- `master_analysis.py` : full battery (preferred DiD; RI; within-USDC event path; Chow break; minute study; gateway/PSM/Curve mechanism series; synthetic control + placebos); writes `results_2026-06-08.json` and three figures.
- `calendar_placebo_timing.py` : controlled six-hour timing contrasts for the USDC-USDT spread at Circle's quantified exposure disclosure and the FDIC backstop; ranks each against same-UTC-hour dates in the 60-day panel, applies Holm across the two primary tests, and reports USDC-only plus anchor and bandwidth sensitivity; since v3.8 (2026-12-17) it also lists each same-hour date a test excludes and why, reruns both tests with the three screened USDC hours restored four ways, ranks them among weekend dates only and among state-matched dates, and adds the 00:00 first-full-hour window and exact-minute contrasts around Circle's 23:50 statement (read from `data/usdc_minute_vwap.csv`); writes `calendar_placebo_timing.json`.
- `phase2_inference.py` : Conley-Taber interval + placebo-permutation event-study envelope; writes `phase2_results.json` and `fig6_placebo_envelope.png`.
- `fig1_price_paths.py` : Figure 1 (hourly price paths, four tokens, three event lines).
- `fig5_mechanism.py` : Figures 5a/5b/5c (on-chain primary-market mint/burn with weekend baselines; PSM absorption; Curve 3pool net flows); all labeled values computed from the CSVs at run time.
- `clii_hac_extensions.py` : the CLII score-set sensitivity battery (4-token / 8-token / 7-token ex-BUSD reruns of Equation 5) and the HAC joint Wald test of the +49 structural break; writes `clii_hac_results.json`. Numbers printed in manuscript Sections 6.2 and 7.3.
- `supf_break_placebo.py` : unknown-break-date sup-F over all candidate hours (+11..+61, classical and HAC) plus the minute-level placebo-announcement randomization, and since v3.8 the minute path from the 22:15 backstop announcement to the PSM's 23:37 reopening (read from `dai_psm_svb_state.json`); writes `supf_results.json`. Section 6.2 and 7.5 numbers.
- `sc_sensitivity.py` : synthetic-control leave-one-out, per-placebo pre-RMSPE, and the post-period mean-absolute-gap level statistic; writes `sc_sensitivity.json`. Section 6.3 numbers.
- `honest_bounds.py` : Rambachan-Roth style relative-magnitudes bounds on the event-study trough and the +49 flanking-window contrast; writes `honest_bounds.json`. Section 7.1a numbers.
- `signature_robustness.py` : drop-Signature-exposed-controls re-estimates (col D, RI, Conley-Taber) per the sourced exposure table; writes `signature_robustness.json`. Section 7.2 numbers.
- `control_peg_contagion.py` : comparison-token paths, the DAI peg-stability-module link, and the artifact screen (added 2026-10-16, v3.6). Measures each token's weekend level, trough, and co-movement with DAI; re-estimates column D under alternative comparison pools (Table A4 rows I and J); reproduces the point estimates of the frozen code-dependency (Table 5), dose-response (Table A6), CLII (Table A7), and cross-sectional placebo tables exactly, then re-estimates Tables 5 and A6 without BUSD and applies the artifact screen (drop any hourly VWAP more than 20 percent from par, every token; 37 rows, one inside the 72-hour window) and a stricter out-of-window screen to Table 6, Table A7, the placebos, and Table 2's text; reports Equations (1) and (4) with token and hour fixed effects; reruns the synthetic control without the module-linked donors. Full-panel two-way fixed effects use a within-transformation estimator (identical coefficients and standard errors to the dummy-variable fit). Reads DAI's exposure from `dai_psm_svb_state.json` and, since 2026-11-02, FRAX's collateral ratio from `frax_usdc_exposure_svb.json`, keeping the v3.7 values at FRAX 0.90 beside them. Writes `control_peg_contagion.json`. Sections 3.1, 3.3, 4.1, 4.3, 6.2, 6.4, 7.1 to 7.3, 8.2, and Appendix A.3 to A.7 numbers. Since v3.8 (2026-12-17) it also writes six blocks after `psm_cap_windows`: correlations with DAI on one common hour set (`dai_correlations_common_hours`); the synthetic control without GUSD and USDP on the main fit's 6 pre-event and 58 post-event hours, with both fits' hour masks (`synthetic_control_ex_psm_identical_hours`); Table A7 columns 3 and 4 over the committed window (`clii_narrow_committed_window`); Table A6 column 1 with USDC, DAI, FRAX, or both interior tokens dropped (`dose_response_influence`); the published-score CLII extension clustered by issuer (`clii_published_scores_issuer_clusters`); and Table 6 columns B to E, the row splits and the raw decomposition over the frozen run's window, each checked against the of-record log (`table6_frozen_window`).
- `lusd_mim_robustness.py` : Table A4 rows F to H, the preferred narrow-window DiD with LUSD, MIM, and BUSD restored in turn, gated on an exact reproduction of column D; since v3.8 (2026-12-17) also each row under the artifact screen (`specs_artifact_screen`). Writes `lusd_mim_robustness.json`. Appendix A.5 numbers.
- `dai_psm_svb_state.py` (added 2026-10-27, v3.7) : DAI's USDC exposure and MakerDAO's USDC peg stability module around the SVB weekend, read from archive-node state on two independent public RPC endpoints that must return identical bytes at every block. Exposure = USDC.balanceOf(MCD_JOIN_PSM_USDC_A) / Vat.debt() at the last block before the hour of SVB's March 8, 2023 announcement (0.383; 0.392 at the market onset); hourly from 2023-03-10 16:00 to 2023-03-13 18:00 UTC it records the PSM's debt, debt ceiling, fee (`tin`, `tout`), and the debt-ceiling instant access module's `gap`, `ttl`, and last increase. Needs network access; writes `dai_psm_svb_state.json`, which `control_peg_contagion.py` and `expand_scope.py` read. Sections 3.3, 4.2, 6.2, Table 1, Table A1, Table A6.
- `frax_usdc_exposure_svb.py` (added 2026-10-31) : FRAX's collateral at the same block as the DAI reader (and at the market onset), read from archive-node state with the same two-endpoint identical-bytes rule, every function selector derived by keccak inside the script, and every address checked by an on-chain read. It reads FRAX's supply, its collateral ratio (`global_collateral_ratio()`), and the collateral the protocol counts (`globalCollateralValue()`, the sum over every registered pool and AMO), and splits that figure into FRAX the protocol's own AMOs hold (counted at the collateral ratio), a bot-stored tracker figure, USDC sent to other chains and recorded at principal, USDC held on Ethereum, and the Curve AMO's 3pool claim. Its output records that a USDC share on DAI's basis cannot be read at that block, with the reasons and the readable bounds; it does not choose a value. Since 2026-11-02 (author decision RULE-SHARE) `control_peg_contagion.py` and `expand_scope.py` read its collateral ratio, 0.920, as FRAX's exposure. Needs network access; writes `frax_usdc_exposure_svb.json`. Cited by `data/variable_definitions.md` row 11.
- `fdusd_depth_duration.py` (added 2026-10-27, v3.7) : depth and duration of the April 2025 FDUSD discount (Binance one-minute klines in `data/fdusd_binance_1m_2025-04/`) against USDC's March 2023 discount (hourly and minute DEX VWAP) on the same $0.97 threshold; writes `fdusd_depth_duration.json`. Section 8.2 numbers.
- `sources/svb_timeline_2023-03/` (added 2026-10-27, v3.7) : primary-source captures for the March 8 to 12, 2023 timeline (SVB and Silvergate 8-Ks with EDGAR acceptance times, FDIC testimony and releases, Federal Reserve joint statement), each with a fetch sidecar and sha256; see its README.md. Section 3.2 and the Silvergate placebo anchor.
- `sources/issuer_statements_2023-03/` (added 2026-12-17, v3.8) : rendered-text captures of The Block's March 13, 2023 Gemini article and DL News's March 14, 2023 TrueUSD article behind Table A5's stated cells, and `sources/svb_timeline_2023-03/` gained the Senate committee's March 28, 2023 hearing record for Gruenberg's testimony; see each folder's README.md.
- `dex_price_validation.py` (added 2026-12-17, v3.8) : what the panel's prices measure and how the headline values compare when trades are priced from their other leg. Reads `data/dune_validation_2026-12-17/` (Dune pulls of 2026-12-17; SQL in `sql/dune_validation_2026-12-17/`): which leg Dune's `amount_usd` values for each token and day; USDC and USDT hourly prices valued from a WETH, WBTC, wstETH or stETH sold leg and by the trade-level median of the sold leg's value over the amount bought; the same per minute for USDC, March 10 to 13; and buy volume by venue. Applies `calendar_placebo_timing.py`'s own tests to each series, beside the committed series, which it must reproduce. Writes `dex_price_validation.json`. Section 4.2 and Appendix A.7 numbers.
- `flow_and_queue_checks.py` (added 2026-12-17, v3.8) : the Curve 3pool's net flows from March 10 00:00 to March 13 01:00 UTC split by the pool events in each transaction (it must reproduce `curve_3pool_hourly.csv`'s nets), and Table 4's queue and PSM senders on complete transfer logs with mints excluded (it must reproduce `data/microdata/d5_findings_summary.json`). Writes `flow_and_queue_checks.json`. Section 6.2 and Table 4 notes.
- `data/issuer_exposure_2026-06-10.json` : per-issuer failed-bank exposure table (SVB, Signature, Silvergate) with per-cell sources, dates, and confidence (manuscript Table A5); revised 2026-12-17, when Gemini's SVB cell moved from inferred to stated (Anadu et al. 2024, note 23), with the earlier entry kept in the cell.
- `sources/a5_epilogue_captures/` : the captures behind Section 8.2's post-2023 episodes, the Dune query behind FDUSD's on-chain range, and `episode_screen.md`, the screened candidates with their dispositions; see its README.notes.md.
- `data/microdata/` : raw Dune extracts and summaries for the address-level mechanism microdata (redemption-queue concentration, PSM pushers, discount-buyer trace; Dune queries 7691255 and 7691262; manuscript Table A4).
- `table2_summary.py` : Table 2 summary statistics, including the disclosed clip rule (depeg_pct winsorized at the panel 1st/99th percentiles [-6.52, +0.99]) and the raw-vs-clipped comparison.
- `exact_repro.py` : headline gate; prints MATCH YES x3 against the v2 committed-panel headline plus a labeled frozen-of-record provenance comparison line.
- `ri_verify.py`, `expand_scope.py` : randomization-inference grid; scope-expansion diagnostic (why cluster-robust treated-group expansion is anti-conservative).
- `requirements.txt` : pinned verified-good stack (Python >= 3.12; verified on 3.14.5).
- `figures/` : the eight committed figures.
- `of_record_provenance/` : frozen 2026-03-31 R script, run log, and output tables (column D -1.6004 / SE 0.6235 / p 0.0425 / N 869).

## Reproduce

Scripts read the CSVs from the working directory and write outputs next to themselves (into `replication/` and `replication/figures/`):

    python3 -m pip install -r requirements.txt
    cd data
    python3 ../master_analysis.py     # results_2026-06-08.json; fig2_event_study, fig_minute_fdic, fig_synthetic_control
    python3 ../calendar_placebo_timing.py # calendar_placebo_timing.json
    python3 ../phase2_inference.py    # phase2_results.json; fig6_placebo_envelope.png
    python3 ../fig1_price_paths.py    # fig1_price_paths.png
    python3 ../fig5_mechanism.py      # fig5a_primary_market, fig5b_psm_absorption, fig5c_curve_3pool
    python3 ../clii_hac_extensions.py # clii_hac_results.json (CLII sensitivity + HAC joint Wald)
    python3 ../supf_break_placebo.py  # supf_results.json (sup-F break placebo + minute randomization)
    python3 ../sc_sensitivity.py      # sc_sensitivity.json (SC leave-one-out + level statistic)
    python3 ../honest_bounds.py       # honest_bounds.json (relative-magnitudes bounds)
    python3 ../signature_robustness.py # signature_robustness.json (drop-exposed-controls re-estimates)
    python3 ../dai_psm_svb_state.py   # dai_psm_svb_state.json (archive-node reads; network; run before control_peg_contagion.py)
    python3 ../frax_usdc_exposure_svb.py # frax_usdc_exposure_svb.json (archive-node reads; network; after dai_psm_svb_state.py; read by control_peg_contagion.py and expand_scope.py)
    python3 ../control_peg_contagion.py # control_peg_contagion.json (comparison-token paths, PSM link, BUSD-print audit)
    python3 ../fdusd_depth_duration.py # fdusd_depth_duration.json (FDUSD versus USDC depth and duration)
    python3 ../lusd_mim_robustness.py # lusd_mim_robustness.json (Table A4 rows F to H, unscreened and screened)
    python3 ../dex_price_validation.py # dex_price_validation.json (valuation legs; independently priced series)
    python3 ../flow_and_queue_checks.py # flow_and_queue_checks.json (3pool by event type; senders on complete logs)
    python3 ../table2_summary.py      # Table 2 summary statistics (stdout)
    python3 ../exact_repro.py         # headline gate: expect MATCH: beta YES, p YES, N YES
    python3 ../ri_verify.py           # randomization-inference grid (stdout)
    python3 ../expand_scope.py        # scope-expansion diagnostic (stdout)

Expected total runtime: ~15 seconds (expand_scope.py's wild-cluster bootstrap dominates). On a heavily loaded host, run the statsmodels scripts with `OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1`: multithreaded BLAS under contention took `clii_hac_extensions.py` from about a minute to more than an hour (measured 2026-10-27).

| Output | Producer |
|---|---|
| `results_2026-06-08.json` | master_analysis.py |
| `calendar_placebo_timing.json` | calendar_placebo_timing.py |
| `dai_psm_svb_state.json` | dai_psm_svb_state.py |
| `frax_usdc_exposure_svb.json` | frax_usdc_exposure_svb.py |
| `fdusd_depth_duration.json` | fdusd_depth_duration.py |
| `phase2_results.json` | phase2_inference.py |
| `clii_hac_results.json` | clii_hac_extensions.py |
| `supf_results.json` | supf_break_placebo.py |
| `sc_sensitivity.json` | sc_sensitivity.py |
| `honest_bounds.json` | honest_bounds.py |
| `signature_robustness.json` | signature_robustness.py |
| `control_peg_contagion.json` | control_peg_contagion.py |
| `lusd_mim_robustness.json` | lusd_mim_robustness.py |
| `dex_price_validation.json` | dex_price_validation.py |
| `flow_and_queue_checks.json` | flow_and_queue_checks.py |
| `figures/fig1_price_paths.png` | fig1_price_paths.py |
| `figures/fig2_event_study.png`, `figures/fig_minute_fdic.png`, `figures/fig_synthetic_control.png` | master_analysis.py |
| `figures/fig5a_primary_market.png`, `figures/fig5b_psm_absorption.png`, `figures/fig5c_curve_3pool.png` | fig5_mechanism.py |
| `figures/fig6_placebo_envelope.png` | phase2_inference.py |

## Dune provenance

All on-chain series come from saved Dune Analytics stress-event queries (program registry: 12 saved queries, IDs 6929860 through 6929892; SVB-window queries feed this archive; the BUSD-window queries 6929881/6929882/6929885 and the sparse USDL/PYUSD queries 6929887/6929888/6929892 feed companion work, not this paper). Per-CSV mapping:

| Dune query ID | Registry key | Feeds |
|---|---|---|
| 6929860 | TS-SVB-01 | `svb_did_panel_hourly.csv` price/volume layer (hourly VWAP, 10 stablecoins) |
| 6929862 | TS-SVB-02 | `usdc_minute_vwap.csv` |
| 6929872 | TS-SVB-03 | `curve_3pool_hourly.csv` |
| 6929874 | TS-SVB-04 | `dai_psm_daily.csv` |
| 6929876 | TS-SVB-05 | Aave v3 liquidations (collected; not used in this archive) |
| 6929879 | TS-SVB-06 | `gateway_flows_hourly.csv` |
| 7691255 | (2026-06-10 microdata pull) | `data/microdata/q7691255_erc20_micro_raw.json` (USDC burn initiators, redemption-queue senders, PSM senders) |
| 7691262 | (2026-06-10 microdata pull) | `data/microdata/q7691262_dex_discount_raw.json` (sub-$0.97 USDC DEX buys, top takers) |
| 7689331 | (2026-06-10 weekend-baseline pull) | `usdc_mint_burn_daily.csv` (zero-address transfers on the Ethereum FiatTokenV2 proxy 0xA0b86991c6218b36c1d19D4a2e9Eb0cE3606eB48, daily mint/burn, 2023-02-10 to 2023-03-14 UTC) |

DEX price/volume scope: Ethereum mainnet, every venue in Dune `dex.trades` (the saved queries apply no venue filter; the paper names Uniswap v3 and Curve as the principal venues), over trades in which the stablecoin is the token bought, each valued at Dune's `amount_usd`; dust filter `amount_usd > 100`. The SQL of the two price queries ships in `sql/` (`TS-SVB-01_6929860.sql`, hourly panel; `TS-SVB-02_6929862.sql`, USDC minutes), copied 2026-12-17 from the program's saved-query capture `handoff/evidence/dune_replication_repro_2026-11-24/sql/`.

**Data vintage note (re-run 2026-11-24).** The committed CSVs are the 2026-03-31 capture. Dune revises `dex.trades` after the fact, so a re-run of a saved query can differ from them. A 2026-11-24 re-run of 6929860 (TS-SVB-01) lost 2 of 10,121 hourly cells and moved total volume by -0.47 percent. For BUSD's hour +28 (2023-03-12 01:00 UTC), the artifact print the paper discusses at $12.56 on 23 trades, the re-run gives $14.85 on 18 trades. It is the same single-swap artifact: one Uniswap v2 swap (tx 0x5879e09539b57af9f3aaee0ca1b024919b026b4bd1113d3886ede913eef6956a) is priced at $91.52 per BUSD, and the hour's other 17 trades average $1.0002. The 2026-03-31 trade list was not saved, so why 23 became 18 cannot be recovered; the 2026-11-24 list is kept with the re-run evidence (handoff/evidence/dune_replication_repro_2026-11-24/, outside this archive). A re-run of 6929862 (TS-SVB-02) reproduces the cited minute low (0.890017) and the 5,757 observations exactly. No estimate in the paper uses a re-run.

## Data rights

The on-chain series are derived aggregates of publicly observable Ethereum blockchain data, queried via the saved Dune Analytics queries above and redistributed here as small derived extracts. Macro series in the panel (DFF, DGS2, DGS10, RRPONTSYD, yield_spread) are U.S. government public-domain data via FRED/Treasury; SOFR is produced by the Federal Reserve Bank of New York. The macro columns are retained in the committed panel for completeness but are unused by the analysis scripts (see `data/variable_definitions.md`).

## Panel-of-record note

The frozen submission run and the committed-panel default differ by a five-hour window anchor, not by a data vintage. The frozen 72-hour bounds correspond to 2023-03-08 02:00 through 2023-03-14 02:00 UTC on the committed panel and reproduce the frozen -1.60 coefficient at N = 869 exactly; the default committed window gives -1.70 at N = 860. The nine-row count difference is confined to thinly traded controls. The within-USDC event path reproduces to the fourth decimal under both anchors, and every conclusion is unchanged. The of-record log and output tables preserve the original run.

## Figure equivalence

Numerical equivalence (every printed estimate, p-value, and figure-labeled quantity) is promised across environments meeting `requirements.txt` version-or-later. Byte-identity of the PNG and JSON artifacts is promised only on the exact pinned stack (Python 3.14.5 + the pinned versions); other matplotlib/freetype builds render byte-different but visually and numerically identical figures.
