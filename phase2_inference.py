import pandas as pd, numpy as np, json, warnings
import statsmodels.formula.api as smf
import matplotlib; matplotlib.use("Agg"); import matplotlib.pyplot as plt
from pathlib import Path
np.random.seed(2026)
HERE = Path(__file__).resolve().parent  # replication/ (this script's own directory); run from data/ per README
FIG = HERE / "figures"

panel=pd.read_csv("svb_did_panel_hourly.csv",parse_dates=['timestamp'])
pc=panel[~panel['token'].isin(['MIM','LUSD'])].copy()
pc=pc[~((pc['token']=='USDC')&(pc['price']<0.80))]
E=pd.Timestamp("2023-03-10 21:00:00")
pn=pc[(pc['timestamp']>=E-pd.Timedelta(hours=72))&(pc['timestamp']<=E+pd.Timedelta(hours=72))].dropna(subset=['depeg_pct']).copy()
pref=pn[pn['token']!='BUSD'].copy()
toks=sorted(pref['token'].unique())

# ---- Conley-Taber (2011) few-treated-unit CI ----
# Per-token placebo DiD effects; the control distribution approximates the estimator's null distribution.
def did(tt,data):
    d=data.copy(); d['tr']=(d['token']==tt).astype(int); d['di']=d['tr']*d['post']
    return smf.ols("depeg_pct ~ tr + post + di",data=d).fit().params['di']
eff={t:did(t,pref) for t in toks}
b_usdc=eff['USDC']
placebos=np.array([eff[t] for t in toks if t!='USDC'])
# CT-style CI: beta_hat - empirical quantiles of the placebo (null) distribution
# 90% interval from the 6-control placebo spread (coarse by construction)
# Conley-Taber: placebos estimate the estimator distribution under no effect -> CENTER them
c_pl=placebos-placebos.mean()
qlo,qhi=np.quantile(c_pl,[0.05,0.95])
ci_lo, ci_hi = b_usdc - qhi, b_usdc - qlo
# rank-based two-sided p (= RI), and whether CI covers 0
ri_p=sum(abs(v)>=abs(b_usdc) for v in eff.values())/len(eff)
print("=== Conley-Taber few-treated-unit inference ===")
print(f"  beta_USDC = {b_usdc:.3f}")
print(f"  control placebo effects: {[round(v,2) for v in placebos]}")
print(f"  placebo mean {placebos.mean():.3f}, sd {placebos.std(ddof=1):.3f}")
print(f"  CT 90% CI for the USDC effect: [{ci_lo:.2f}, {ci_hi:.2f}]  -> covers 0: {ci_lo<=0<=ci_hi}")
print(f"  rank-based two-sided p (= randomization inference): {ri_p:.3f}")

# ---- Placebo-permutation event-study envelope ----
# For each token, estimate its event-study path (token-as-treated), of-record spec.
def es_path(tt,data):
    d=data.copy(); d['hb']=d['hours_binned'].astype(int); d['trt']=(d['token']==tt).astype(int)
    bvals=sorted([b for b in d['hb'].unique() if b!=-1])
    def sf(b): return ('bn'+str(-b)) if b<0 else ('bp'+str(b))
    # Scoped suppression: the per-bin indicator-insertion loop emits pandas PerformanceWarning
    # (frame fragmentation); harmless at this scale, silenced to keep the run log clean.
    with warnings.catch_warnings():
        warnings.simplefilter("ignore", pd.errors.PerformanceWarning)
        for b in bvals: d[sf(b)]=(d['hb']==b)*d['trt']
    cols=[sf(b) for b in bvals]
    m=smf.ols("depeg_pct ~ "+" + ".join(cols)+" + C(token)",data=d).fit()
    def ub(c): s=c; return -int(s[2:]) if s.startswith('bn') else int(s[2:])
    return {ub(c):m.params[c] for c in cols if c in m.params}
paths={t:es_path(t,pn[pn['token']!='BUSD']) for t in toks}
# common event-time grid
ks=sorted(set.intersection(*[set(paths[t].keys()) for t in toks]))
usdc_path=np.array([paths['USDC'][k] for k in ks])
ctrl=np.array([[paths[t][k] for k in ks] for t in toks if t!='USDC'])
env_lo=ctrl.min(0); env_hi=ctrl.max(0)
post_ks=[i for i,k in enumerate(ks) if k>=0]
usdc_outside=sum(1 for i in post_ks if usdc_path[i]<env_lo[i] or usdc_path[i]>env_hi[i])
usdc_trough=usdc_path.min(); ctrl_trough=ctrl.min()
print("\n=== Placebo-permutation event-study envelope ===")
print(f"  USDC event-study trough {usdc_trough:.2f} vs most extreme control-placebo value {ctrl_trough:.2f}")
print(f"  USDC outside the control-placebo envelope at {usdc_outside}/{len(post_ks)} post-event hours")
# figure
fig,ax=plt.subplots(figsize=(9,4.5))
for t in toks:
    if t=='USDC': continue
    ax.plot(ks,[paths[t][k] for k in ks],color='gray',lw=0.6,alpha=0.6)
ax.plot(ks,usdc_path,color='navy',lw=1.6,label='USDC (treated)')
ax.plot([],[],color='gray',lw=0.6,label='Control tokens (placebo)')
ax.axhline(0,color='k',lw=0.4); ax.axvline(0,color='red',ls='--',lw=0.8,label='SVB')
ax.axvline(49,color='green',ls='--',lw=0.8,label='FDIC backstop (+49)')
ax.set_xlabel('Hours from SVB announcement'); ax.set_ylabel('Event-study coefficient (pp)')
ax.set_title('A5 Fig 6: Placebo-permutation event-study envelope\nUSDC vs each control token treated as placebo')
ax.legend(fontsize=8)
plt.tight_layout(); plt.savefig(FIG/'fig6_placebo_envelope.png',dpi=140); plt.close()
print("  figure: fig6_placebo_envelope.png")

out={"conley_taber":{"beta_usdc":round(b_usdc,3),"placebo_effects":[round(v,3) for v in placebos],
     "ci90":[round(ci_lo,2),round(ci_hi,2)],"covers_zero":bool(ci_lo<=0<=ci_hi),"rank_p":round(ri_p,3)},
     "es_placebo_envelope":{"usdc_trough":round(usdc_trough,2),"most_extreme_control":round(ctrl_trough,2),
     "usdc_outside_post_hours":usdc_outside,"n_post_hours":len(post_ks)}}
json.dump(out,open(HERE/"phase2_results.json","w"),indent=1)
print("\nphase2_results.json written")
