# A5 Figure 5 (mechanism triptych): generates fig5a_primary_market.png,
# fig5b_psm_absorption.png, fig5c_curve_3pool.png from the committed mechanism CSVs.
# Run from data/ per README: cd data && python3 ../fig5_mechanism.py
# All labeled values in the figure titles are computed from the CSVs at run time
# (nothing hardcoded), so the figures are self-verifying against the data.
import pandas as pd, numpy as np, matplotlib
matplotlib.use("Agg"); import matplotlib.pyplot as plt
from pathlib import Path
FIG = Path(__file__).resolve().parent / "figures"
FIG.mkdir(parents=True, exist_ok=True)
BLUE, RED = 'steelblue', 'indianred'

# ---------- Fig 5a: USDC primary-market mint/burn, on-chain daily (Feb 15 - Mar 14) ----------
# Source: data/usdc_mint_burn_daily.csv (zero-address transfers on the Ethereum
# FiatTokenV2 proxy 0xA0b86991c6218b36c1d19D4a2e9Eb0cE3606eB48; Dune query 7689331).
# Shows the structural weekend regime (shaded) plus the crisis-weekend anomaly:
# Saturday Mar 11 burn surge and Sunday Mar 12 sharply reduced minting ($19M) against burns ($183M).
mb = pd.read_csv("usdc_mint_burn_daily.csv", parse_dates=['date'])
mb = mb[(mb['date'] >= pd.Timestamp('2023-02-15')) & (mb['date'] <= pd.Timestamp('2023-03-14'))].reset_index(drop=True)
x = np.arange(len(mb))
fig, ax = plt.subplots(figsize=(11, 4.5))
ax.bar(x - 0.2, mb['mint_usd'] / 1e9, width=0.4, color=BLUE, label='On-chain mint')
ax.bar(x + 0.2, mb['burn_usd'] / 1e9, width=0.4, color=RED, label='On-chain burn (redemption)')
for i, d in enumerate(mb['date']):
    if d.dayofweek >= 5:
        ax.axvspan(i - 0.5, i + 0.5, color='gray', alpha=0.12, lw=0)
svb_i = int(mb.index[mb['date'] == pd.Timestamp('2023-03-10')][0])
fdic_i = int(mb.index[mb['date'] == pd.Timestamp('2023-03-12')][0])
ax.axvline(svb_i + 21/24 - 0.5, color='red', ls='--', lw=0.9, label='Event hour 0 (Mar 10 21:00 UTC)')
ax.axvline(fdic_i + 22/24 - 0.5, color='green', ls='--', lw=0.9, label='FDIC backstop (Mar 12 ~22:15 UTC)')
ax.set_xticks(x[::2]); ax.set_xticklabels([d.strftime('%b %d') for d in mb['date'][::2]], fontsize=7)
ax.set_ylabel('Daily volume ($B)')
sat = mb.loc[mb['date'] == pd.Timestamp('2023-03-11')]
sun = mb.loc[mb['date'] == pd.Timestamp('2023-03-12')]
base_sat_burn = mb[(mb['date'].dt.dayofweek == 5) & (mb['date'] < pd.Timestamp('2023-03-11'))]['burn_usd'].max()
ax.set_title('A5 Fig 5a: USDC on-chain primary-market mint and burn, daily (weekends shaded)\n'
             f"Crisis Saturday burn \\${float(sat['burn_usd'].iloc[0])/1e9:.2f}B vs prior-Saturday max \\${base_sat_burn/1e6:.0f}M; "
             f"crisis Sunday mint \\${float(sun['mint_usd'].iloc[0])/1e6:.0f}M vs burn \\${float(sun['burn_usd'].iloc[0])/1e6:.0f}M")
ax.legend(fontsize=8)
plt.tight_layout(); plt.savefig(FIG/'fig5a_primary_market.png', dpi=120); plt.close()
print(f"fig5a: crisis Sat burn ${float(sat['burn_usd'].iloc[0])/1e9:.2f}B (prior-Sat max ${base_sat_burn/1e6:.0f}M); "
      f"crisis Sun mint ${float(sun['mint_usd'].iloc[0])/1e6:.0f}M burn ${float(sun['burn_usd'].iloc[0])/1e6:.0f}M")

# ---------- Fig 5b: MakerDAO PSM net USDC absorption (daily) ----------
psm = pd.read_csv("dai_psm_daily.csv", parse_dates=['day'])
w = psm[(psm['day'] >= pd.Timestamp('2023-03-08')) & (psm['day'] <= pd.Timestamp('2023-03-15'))].copy()
w['net_B'] = w['net_change'] / 1e9
mar11 = float(w.loc[w['day'] == pd.Timestamp('2023-03-11'), 'net_B'].iloc[0])
fig, ax = plt.subplots(figsize=(9, 4.5))
ax.bar(np.arange(len(w)), w['net_B'].values, color=[RED if v > 0 else BLUE for v in w['net_B']])
ax.axhline(0, color='gray', lw=0.6)
ax.set_xticks(np.arange(len(w))); ax.set_xticklabels([d.strftime('Mar %d') for d in w['day']])
ax.set_ylabel('PSM net USDC change ($B; positive = USDC pushed IN)')
ax.set_title('A5 Fig 5b: USDC pushed INTO the MakerDAO PSM at par as holders fled\n'
             f'(+${mar11:.2f}B Mar 11): the accounting-identity conduit that depegged DAI')
plt.tight_layout(); plt.savefig(FIG/'fig5b_psm_absorption.png', dpi=120); plt.close()
print(f"fig5b: PSM net USDC change Mar 11 = +${mar11:.3f}B")
# Pin the PSM flows PAPER.md prints ("absorbed $1.30 billion of USDC in one day"; "Gross inflow was
# $1.39 billion and net inflow $1.30 billion"; "about $2.2 billion net from March 10 to 12"), so drift
# between the data and the text fails the run instead of silently retitling the figure.
_mar11_gross = float(psm.loc[psm['day'] == pd.Timestamp('2023-03-11'), 'usdc_inflow'].iloc[0]) / 1e9
_net_3d = float(psm.loc[psm['day'].between(pd.Timestamp('2023-03-10'), pd.Timestamp('2023-03-12')), 'net_change'].sum()) / 1e9
if not (round(mar11, 2) == 1.30 and round(_mar11_gross, 2) == 1.39 and round(_net_3d, 1) == 2.2):
    raise SystemExit(f"PIN FAIL: PSM flows no longer match the printed $1.30B / $1.39B / about $2.2B "
                     f"(got {mar11:.3f}, {_mar11_gross:.3f}, {_net_3d:.3f})")

# ---------- Fig 5c: Curve 3pool net flows by token (crisis window) ----------
cv = pd.read_csv("curve_3pool_hourly.csv", parse_dates=['hour'])
cv['hour'] = cv['hour'].dt.tz_localize(None)
# Same crisis window as master_analysis.py section 7: Mar 10 00:00 through Mar 13 00:00 UTC inclusive
cwin = cv[(cv['hour'] >= pd.Timestamp('2023-03-10')) & (cv['hour'] <= pd.Timestamp('2023-03-13'))]
agg = cwin.groupby('token')[['pool_inflow','pool_outflow']].sum()
net_m = (agg['pool_inflow'] - agg['pool_outflow']) / 1e6     # net flow, $M
gross_b = (agg['pool_inflow'] + agg['pool_outflow']) / 1e9   # gross turnover, $B
toks = list(agg.index)  # DAI, USDC, USDT (alphabetical)
fig, ax = plt.subplots(figsize=(8, 4.5))
ax.bar(np.arange(len(toks)), net_m.values, color=[RED if v > 0 else BLUE for v in net_m])
ax.axhline(0, color='gray', lw=0.6)
ax.set_xticks(np.arange(len(toks))); ax.set_xticklabels(toks)
ax.set_ylabel('Curve 3pool NET flow ($M; +=into pool)')
ax.set_title(f"A5 Fig 5c: Curve 3pool, USDT withdrawn (-${abs(net_m['USDT']):.0f}M), USDC/DAI accumulated\n"
             f"(gross turnover: USDC ${gross_b['USDC']:.1f}B, USDT ${gross_b['USDT']:.1f}B, DAI ${gross_b['DAI']:.1f}B)")
plt.tight_layout(); plt.savefig(FIG/'fig5c_curve_3pool.png', dpi=120); plt.close()
print(f"fig5c: net flows Mar 10-13 ($M): " + ", ".join(f"{t} {net_m[t]:+.1f}" for t in toks))
print("wrote fig5a_primary_market.png, fig5b_psm_absorption.png, fig5c_curve_3pool.png")
