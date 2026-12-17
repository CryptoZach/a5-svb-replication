import pandas as pd, numpy as np, json, warnings
from scipy import stats, optimize
import statsmodels.formula.api as smf
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
np.random.seed(2026)

from pathlib import Path
OUT = Path(__file__).resolve().parent  # replication/ (this script's own directory); run from data/ per README
FIG = OUT / "figures"
import os; os.makedirs(FIG, exist_ok=True)
R = {}

# ---------- Load + clean (exact R recipe) ----------
panel = pd.read_csv("svb_did_panel_hourly.csv", parse_dates=['timestamp'])
pc = panel[~panel['token'].isin(['MIM','LUSD'])].copy()
pc = pc[~((pc['token']=='USDC') & (pc['price']<0.80))]
EVENT = pd.Timestamp("2023-03-10 21:00:00"); FDIC = pd.Timestamp("2023-03-12 22:00:00")  # hour +49, the announcement bin (~22:15 UTC)
pn = pc[(pc['timestamp']>=EVENT-pd.Timedelta(hours=72)) & (pc['timestamp']<=EVENT+pd.Timedelta(hours=72))].dropna(subset=['depeg_pct'])
pref = pn[pn['token']!='BUSD'].copy()
R['panel'] = {'N_pref': int(len(pref)), 'tokens': sorted(pref['token'].unique()), 'G': pref['token'].nunique()}

# ---------- 1. Baseline DiD + RI ----------
mb = smf.ols("depeg_pct ~ treated*post", data=pref).fit(cov_type='cluster', cov_kwds={'groups':pref['token']})
G = pref['token'].nunique()
b, se = mb.params['treated:post'], mb.bse['treated:post']
R['baseline'] = {'beta': round(b,3), 'se': round(se,3), 'p_clusterT': round(2*stats.t.sf(abs(b/se),df=G-1),4), 'N': int(mb.nobs), 'G': G}
def did_beta(tt):
    d=pref.copy(); d['tr']=(d['token']==tt).astype(int); d['di']=d['tr']*d['post']
    return smf.ols("depeg_pct ~ tr + post + di", data=d).fit().params['di']
toks = sorted(pref['token'].unique()); betas={t:did_beta(t) for t in toks}
real=betas['USDC']; ri_p=sum(abs(betas[t])>=abs(real) for t in toks)/len(toks)
R['randomization_inference'] = {'usdc_beta': round(real,3), 'placebos': {t:round(betas[t],3) for t in toks},
    'usdc_abs_rank': sorted(toks,key=lambda t:-abs(betas[t])).index('USDC')+1, 'n_tokens': len(toks),
    'ri_p': round(ri_p,3), 'min_achievable_p': round(1/len(toks),3)}

# ---------- 2. Within-USDC event-time path ----------
# Of-record spec: i(hours_binned, treated, ref=-1) | token.
# With no common time effects, controls contribute token intercepts but do not
# define a contemporaneous counterfactual path. Do not use this specification
# for a joint parallel-trends test or per-horizon clustered inference.
es = pref.copy()
es['hb'] = es['hours_binned'].astype(int)
def safe(b): return ('bn'+str(-b)) if b<0 else ('bp'+str(b))
bvals = sorted([b for b in es['hb'].unique() if b!=-1])
# Scoped suppression: the per-bin indicator-insertion loop emits pandas PerformanceWarning
# (frame fragmentation); harmless for a one-shot ~1k-row estimation, silenced to keep the run log clean.
with warnings.catch_warnings():
    warnings.simplefilter("ignore", pd.errors.PerformanceWarning)
    for b in bvals: es[safe(b)+'_tr'] = (es['hb']==b).astype(int)*es['treated']
trcols = [safe(b)+'_tr' for b in bvals]
f = "depeg_pct ~ " + " + ".join(trcols) + " + C(token)"
mes = smf.ols(f, data=es).fit(cov_type='cluster', cov_kwds={'groups':es['token']})
def unsafe(c):
    s=c.replace('_tr',''); return -int(s[2:]) if s.startswith('bn') else int(s[2:])
post_betas = {unsafe(c): mes.params[c] for c in trcols if c in mes.params}
trough_k = min(post_betas, key=lambda k: post_betas[k])
pre_betas = [v for k,v in post_betas.items() if k<0]
R['event_study'] = {'trough_k': trough_k, 'trough_beta': round(post_betas[trough_k],2),
    'pre_mean_abs': round(np.mean([abs(v) for v in pre_betas]),3), 'n_pre_coefs': len(pre_betas)}
# Figure 2: event study
fig,ax=plt.subplots(figsize=(9,4.5))
ks=sorted(post_betas); ax.axhline(0,color='gray',lw=0.6); ax.axvline(0,color='red',ls='--',lw=0.8,label='Market onset (21:00 UTC)')
ax.axvline((FDIC-EVENT).total_seconds()/3600,color='green',ls='--',lw=0.8,label='FDIC backstop (+49)')
ax.plot(ks,[post_betas[k] for k in ks],color='navy',lw=1.3)
ax.set_xlabel('Hours from market-onset anchor'); ax.set_ylabel('USDC deviation from reference hour (pp)')
ax.set_title('A5 Figure 2: Within-USDC event-time path'); ax.legend(fontsize=8)
plt.tight_layout(); plt.savefig(FIG/'fig2_event_study.png',dpi=140); plt.close()

# ---------- 3. Structural break (Chow) on USDC recovery at FDIC ----------
u = pn[pn['token']=='USDC'].sort_values('timestamp').copy()
upost = u[u['timestamp']>=EVENT].copy()
upost['t'] = (upost['timestamp']-EVENT).dt.total_seconds()/3600
upost['post_fdic'] = (upost['timestamp']>=FDIC).astype(int)
upost['t_fdic'] = upost['t']*upost['post_fdic']
mc = smf.ols("depeg_pct ~ t + post_fdic + t_fdic", data=upost).fit(cov_type='HAC', cov_kwds={'maxlags':5})
# Chow F: does the slope/intercept break at FDIC?
from statsmodels.stats.api import anova_lm
m_restr = smf.ols("depeg_pct ~ t", data=upost).fit()
m_full  = smf.ols("depeg_pct ~ t + post_fdic + t_fdic", data=upost).fit()
fstat = ((m_restr.ssr-m_full.ssr)/2)/(m_full.ssr/(m_full.nobs-4))
chow_p = stats.f.sf(fstat, 2, m_full.nobs-4)
R['structural_break_FDIC'] = {'slope_pre_fdic': round(mc.params['t'],3), 'slope_change': round(mc.params['t_fdic'],3),
    'slope_change_p_HAC': round(mc.pvalues['t_fdic'],4), 'chow_F': round(fstat,2), 'chow_p': float(f"{chow_p:.2e}"), 'N': int(m_full.nobs)}

# ---------- 4. Minute event study around FDIC ----------
mv = pd.read_csv("usdc_minute_vwap.csv", parse_dates=['minute'])
mv['minute']=mv['minute'].dt.tz_localize(None)
mv['dep'] = (mv['vwap_usd']-1)*100
mv_pre = mv[(mv['minute']>=FDIC-pd.Timedelta(hours=6)) & (mv['minute']<FDIC)]['dep']
mv_post = mv[(mv['minute']>=FDIC) & (mv['minute']<FDIC+pd.Timedelta(hours=6))]['dep']
R['minute_event_study'] = {'n_minutes': int(len(mv)), 'trough_dep': round(mv['dep'].min(),2),
    'trough_minute': str(mv.loc[mv['dep'].idxmin(),'minute']),
    'mean_6h_pre_fdic': round(mv_pre.mean(),2), 'mean_6h_post_fdic': round(mv_post.mean(),2),
    'recovery_6h': round(mv_post.mean()-mv_pre.mean(),2)}
fig,ax=plt.subplots(figsize=(9,4))
ax.plot(mv['minute'],mv['dep'],color='navy',lw=0.5); ax.axhline(0,color='gray',lw=0.5)
ax.axvline(FDIC,color='green',ls='--',lw=0.9,label='FDIC backstop (Mar 12 ~22:00 UTC, +49)')
ax.set_ylabel('USDC depeg (pp)'); ax.set_title('A5: Minute-level USDC depeg around the FDIC backstop'); ax.legend(fontsize=8)
plt.tight_layout(); plt.savefig(FIG/'fig_minute_fdic.png',dpi=140); plt.close()

# ---------- 5. Primary-market freeze (Circle gateway) ----------
gf = pd.read_csv("gateway_flows_hourly.csv", parse_dates=['hour'])
gf['hour']=gf['hour'].dt.tz_localize(None)
circ = gf[gf['gateway']=='circle']
# weekend = Mar 11 00:00 to Mar 13 00:00 (SVB seizure Fri eve to Mon); weekday baseline = Mar 9-10
wk = circ[(circ['hour']>=pd.Timestamp('2023-03-11')) & (circ['hour']<pd.Timestamp('2023-03-13'))]
bl = circ[(circ['hour']>=pd.Timestamp('2023-03-09')) & (circ['hour']<pd.Timestamp('2023-03-11'))]
R['primary_market_freeze'] = {
    'circle_tx_per_hr_weekday': round(bl['tx_count'].sum()/ (len(bl['hour'].unique()) or 1),1),
    'circle_tx_per_hr_weekend': round(wk['tx_count'].sum()/ (len(wk['hour'].unique()) or 1),1),
    'circle_vol_weekday_total': round(bl['volume_usd'].sum()/1e6,1),
    'circle_vol_weekend_total': round(wk['volume_usd'].sum()/1e6,1)}

# ---------- 6. PSM drawdown ----------
psm = pd.read_csv("dai_psm_daily.csv", parse_dates=['day'])
crisis = psm[(psm['day']>=pd.Timestamp('2023-03-10')) & (psm['day']<=pd.Timestamp('2023-03-14'))]
R['psm_drawdown'] = {'net_change_crisis_total_musd': round(crisis['net_change'].sum()/1e6,1),
    'worst_day': str(crisis.loc[crisis['net_change'].idxmin(),'day'].date()),
    'worst_day_net_musd': round(crisis['net_change'].min()/1e6,1)}

# ---------- 7. Curve 3pool imbalance ----------
cv = pd.read_csv("curve_3pool_hourly.csv", parse_dates=['hour'])
cv['hour']=cv['hour'].dt.tz_localize(None)
cwin = cv[(cv['hour']>=pd.Timestamp('2023-03-10')) & (cv['hour']<=pd.Timestamp('2023-03-13'))]
piv = cwin.groupby('token')[['pool_inflow','pool_outflow']].sum()/1e6
R['curve_3pool'] = {t:{'inflow_musd':round(piv.loc[t,'pool_inflow'],1),'outflow_musd':round(piv.loc[t,'pool_outflow'],1)} for t in piv.index}

# ---------- 8. Synthetic control + placebo permutation ----------
# build wide depeg matrix by hour for treated USDC + clean donors
donors = ['USDT','GUSD','USDP','TUSD']
wide = pn[pn['token'].isin(['USDC']+donors)].pivot_table(index='hours_from_event',columns='token',values='depeg_pct')
wide = wide.dropna()
pre = wide[wide.index<0]; postm = wide[wide.index>=0]
def sc_fit(treated_col, donor_cols, pre, full):
    Y0 = pre[donor_cols].values; y1 = pre[treated_col].values
    n=len(donor_cols)
    def loss(w): return np.mean((y1 - Y0@w)**2)
    cons=[{'type':'eq','fun':lambda w:w.sum()-1}]; bnds=[(0,1)]*n
    res=optimize.minimize(loss, np.ones(n)/n, bounds=bnds, constraints=cons, method='SLSQP')
    w=res.x
    synth_full = full[donor_cols].values@w
    gap = full[treated_col].values - synth_full
    pre_mask = full.index<0; post_mask = full.index>=0
    rmspe_pre = np.sqrt(np.mean(gap[pre_mask]**2)); rmspe_post=np.sqrt(np.mean(gap[post_mask]**2))
    return w, gap, rmspe_pre, rmspe_post, (rmspe_post/rmspe_pre if rmspe_pre>0 else np.nan)
w,gap,rpre,rpost,ratio_usdc = sc_fit('USDC',donors,pre,wide)
# placebo: each donor as treated, donor pool = others (+USDC excluded for clean placebo? keep USDC out)
ratios={'USDC':ratio_usdc}
for d in donors:
    dd=[x for x in donors if x!=d]
    _,_,_,_,r = sc_fit(d, dd, pre, wide); ratios[d]=r
sc_p = sum(1 for k,v in ratios.items() if v>=ratio_usdc)/len(ratios)
R['synthetic_control'] = {'donor_weights':{donors[i]:round(w[i],3) for i in range(len(donors))},
    'rmspe_pre':round(rpre,3),'rmspe_post':round(rpost,3),'post_pre_ratio_usdc':round(ratio_usdc,2),
    'placebo_ratios':{k:round(v,2) for k,v in ratios.items()},'sc_placebo_p':round(sc_p,3),'n_units':len(ratios)}
# Figure: SC gap
fig,ax=plt.subplots(figsize=(9,4.2))
ax.axhline(0,color='gray',lw=0.6); ax.axvline(0,color='red',ls='--',lw=0.8,label='SVB')
ax.plot(wide.index, wide['USDC'].values, color='navy',lw=1.2,label='USDC actual')
ax.plot(wide.index, wide[donors].values@w, color='orange',ls='--',lw=1.2,label='Synthetic USDC')
ax.set_xlabel('Hours from SVB'); ax.set_ylabel('depeg (pp)'); ax.set_title('A5: Synthetic control, USDC vs synthetic counterfactual'); ax.legend(fontsize=8)
plt.tight_layout(); plt.savefig(FIG/'fig_synthetic_control.png',dpi=140); plt.close()

print(json.dumps(R, indent=1, default=str))
json.dump(R, open(OUT/"results_2026-06-08.json","w"), indent=1, default=str)
print("\nFIGURES:", os.listdir(FIG))
