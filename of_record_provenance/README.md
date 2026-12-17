# A5 of-record provenance (recovered 2026-06-08)

These are the original estimation artifacts that produced the FROZEN A5 submission
numbers, located on 2026-06-08 at ~/Research/paper1/. They confirm every frozen
figure and resolve the prior "unrecoverable panel" concern.

- `estimate_corrected.R`: the original estimation script (run 2026-03-31). The
  preferred-spec recipe is byte-identical to the reproduction recipe used in the
  2026-06-08 inference audit.
- `corrected_log.txt`: the 2026-03-31 run log. Confirms: raw 10091 obs / clean 8550 /
  narrow 1007 / column D (drop BUSD) beta=-1.6004 SE=0.6235 p=0.0425 N=869; event
  study trough -9.7674 at hour 10; pre-event |mean| 0.0296; placebos 0.3225 / 0.3004.
- `table2_corrected.csv` and the other `*_corrected.csv`: the of-record output tables.

Recovery finding: the exact 869-row INPUT panel CSV is not byte-recoverable (the
current ~/Research/paper1/data/svb_did_panel_hourly.csv is a re-pull whose thin-token
hourly coverage differs by ~9 narrow-window rows, giving column D = -1.70/N=860). But
the EVENT STUDY and PRE-TRENDS reproduce to the fourth decimal on the current panel
when the of-record event-study spec (i(hours_binned, treated, ref=-1) | token) is used.
The earlier audit's "vintage gap" on the event study was a spec error in the audit's
recompute (raw hours + two-way FE), not a data difference; corrected 2026-06-08.

## v3.5 exhibit renumbering map (2026-07-11)

The Draft v3.5 thesis-first freeze renumbered figures, tables, and equations
sequentially by order of first appearance (main-text exhibits get plain numbers;
appendix-only exhibits get A-numbers). FILE NAMES DID NOT CHANGE: the of-record CSVs
and figure PNGs keep their historical names, so a frozen file's name may encode an
OLD label. Use this map to trace any frozen CSV, figure, or prior SSRN version (v3_4
and earlier, 46pp) to its current v3.5 label.

Figures (PNG file name unchanged):
- Figure 5a -> Figure 3a  (fig5a_primary_market.png; mint and burn)
- Figure 5b -> Figure 3b  (fig5b_psm_absorption.png; PSM net flow)
- Figure 5c -> Figure 3c  (fig5c_curve_3pool.png; Curve 3pool)
- Figures 1, 2, 4, A1, A2 unchanged.

Tables (backing file name unchanged):
- Table A6 -> Table 3   (same-hour timing; calendar_placebo_timing.py)
- Table A4 -> Table 4   (flow concentration; data/microdata/)
- Table 4  -> Table 5   (code transmission; of_record_provenance/table3_contagion_corrected.csv)
- Table 3  -> Table 6   (main DiD; master_analysis.py)
- Table 6  -> Table A4  (alternative controls; master_analysis.py + lusd_mim_robustness.py)
- Table 5  -> Table A6  (dose response; of_record_provenance/table4_dose_corrected.csv)
- Table 7  -> Table A7  (CLII; of_record_provenance/table_clii_corrected.csv)
- Tables 1, 2, A1, A2, A3, A5 unchanged.
- The of-record CSV names (table3_contagion_corrected.csv, table4_dose_corrected.csv)
  encode the OLD numbering and are intentionally left unchanged for frozen-artifact
  traceability; only the in-paper label moved.

Equations (renumbered by first appearance):
- Equation (3) -> Equation (1)  (code-channel DiD among non-USDC tokens)
- Equation (1) -> Equation (2)  (main cross-sectional DiD)
- Equation (2) -> Equation (3)  (within-USDC event path)
- Equations (4) dose and (5) CLII unchanged.
