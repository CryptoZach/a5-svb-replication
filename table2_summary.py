# A5 Table 2 (summary statistics) generator.
#
# DISCLOSURE: the paper's Table 2 statistics are computed on depeg_pct CLIPPED
# (winsorized) at the 1st and 99th percentiles of the panel. This clip was not
# disclosed in the v1 manuscript; this script documents the exact rule and prints
# both the clipped table (which reproduces the printed Table 2, including the
# constant -6.52 entries in the Min column, an artifact of the clip floor) and
# the raw, unclipped comparison.
#
# Clip rule, exactly:
#   1. Load data/svb_did_panel_hourly.csv (10 tokens, hourly, 2023-02-15 to 2023-04-15).
#   2. Drop MIM and LUSD (the two tokens excluded from every analysis sample).
#   3. Keep ALL remaining rows with non-missing depeg_pct: the FULL eight-token window,
#      BEFORE the USDC price<0.80 outlier filter and BEFORE the +/-72h narrow-window
#      cut (N = 8,553).
#   4. Percentile bounds on that sample: p1 = -6.5242, p99 = +0.9889, i.e. the
#      [-6.52, +0.99] bounds visible in the printed table.
#   5. Clip depeg_pct into [p1, p99]; report per-token N / Mean / SD / Min / Max.
#
# Run from data/ per README: cd data && python3 ../table2_summary.py
import pandas as pd, numpy as np

panel = pd.read_csv("svb_did_panel_hourly.csv", parse_dates=['timestamp'])
samp = panel[~panel['token'].isin(['MIM', 'LUSD'])].dropna(subset=['depeg_pct']).copy()

lo, hi = np.percentile(samp['depeg_pct'], [1, 99])
print("=== A5 Table 2 clip rule ===")
print(f"  sample: eight-token full window (MIM/LUSD dropped; no other filters), N={len(samp)}")
print(f"  clip bounds = panel 1st/99th percentiles of depeg_pct: [{lo:.4f}, {hi:.4f}]")
print(f"  (printed in the paper as [-6.52, +0.99])")

samp['depeg_clipped'] = samp['depeg_pct'].clip(lo, hi)

def stats_table(col):
    g = samp.groupby('token')[col].agg(N='count', Mean='mean', SD='std', Min='min', Max='max')
    allrow = samp[col].agg(N='count', Mean='mean', SD='std', Min='min', Max='max')
    g.loc['All'] = allrow
    g['N'] = g['N'].astype(int)
    return g.round(2)

print("\n=== Table 2 (CLIPPED depeg_pct; reproduces the printed table) ===")
print(stats_table('depeg_clipped').to_string())

print("\n=== Raw (UNCLIPPED) comparison ===")
print(stats_table('depeg_pct').to_string())

n_floor = int((samp['depeg_pct'] < lo).sum()); n_ceil = int((samp['depeg_pct'] > hi).sum())
print(f"\nRows clipped: {n_floor} at the floor ({n_floor/len(samp)*100:.1f}%), "
      f"{n_ceil} at the ceiling ({n_ceil/len(samp)*100:.1f}%); "
      f"the clip floor {lo:.2f} appears verbatim in the Min column for every token whose "
      f"raw minimum lies below it.")
