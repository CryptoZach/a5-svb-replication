import pandas as pd, numpy as np
from scipy import stats
import statsmodels.formula.api as smf
np.random.seed(2026)

panel = pd.read_csv("svb_did_panel_hourly.csv", parse_dates=['timestamp'])
pc = panel[~panel['token'].isin(['MIM','LUSD'])].copy()
pc = pc[~((pc['token']=='USDC') & (pc['price']<0.80))]
EVENT = pd.Timestamp("2023-03-10 21:00:00")
pn = pc[(pc['timestamp']>=EVENT-pd.Timedelta(hours=72)) & (pc['timestamp']<=EVENT+pd.Timedelta(hours=72))].copy()
pn = pn.dropna(subset=['depeg_pct'])

def cluster_t(m, key, G):
    b, se = m.params[key], m.bse[key]
    return b, se, 2*stats.t.sf(abs(b/se), df=G-1)

# Baseline on this panel (USDC-only treated, no FE)
base = pn[pn['token']!='BUSD'].copy()
mb = smf.ols("depeg_pct ~ treated*post", data=base).fit(cov_type='cluster', cov_kwds={'groups': base['token']})
b,se,p = cluster_t(mb,'treated:post', base['token'].nunique())
print(f"[BASELINE this-panel] USDC-only, no FE: b={b:.3f} se={se:.3f} p={p:.4f} N={int(mb.nobs)} G={base['token'].nunique()}")

# --- EXPANSION 1: broaden treated to USDC+DAI+FRAX (any USDC exposure), TWFE, cluster ---
e1 = pn[pn['token']!='BUSD'].copy()
e1['treated_exp'] = e1['token'].isin(['USDC','DAI','FRAX']).astype(int)
e1['did_exp'] = e1['treated_exp']*e1['post']
m1 = smf.ols("depeg_pct ~ did_exp + C(token) + C(hours_from_event)", data=e1).fit(
    cov_type='cluster', cov_kwds={'groups': e1['token']})
b,se,p = cluster_t(m1,'did_exp', e1['token'].nunique())
print(f"[EXPAND-1] treated={{USDC,DAI,FRAX}} TWFE cluster: b={b:.3f} se={se:.3f} p={p:.4f} N={int(m1.nobs)} G={e1['token'].nunique()} (treated clusters=3)")

# --- EXPANSION 2: continuous dose (usdc_exposure_pct) x post, TWFE, cluster ---
# DAI's exposure comes from the archive-node producer since v3.7; the panel column keeps the superseded 0.329.
# The v3.7 line at FRAX 0.90 read b=-2.951 se=0.804 p=0.0104 N=860 G=7 (control_peg_contagion.json keeps it).
import json
from pathlib import Path
e2 = pn[pn['token']!='BUSD'].copy()
e2.loc[e2['token']=='DAI','usdc_exposure_pct'] = json.load(
    open(Path(__file__).resolve().parent / "dai_psm_svb_state.json"))["dai_usdc_exposure"]
# FRAX at its collateral ratio at the same block since 2026-11-02 (author decision RULE-SHARE,
# handoff/decisions/a5-v37-frax-exposure-which-value-table-a6-prints.md; frax_usdc_exposure_svb.json).
e2.loc[e2['token']=='FRAX','usdc_exposure_pct'] = json.load(
    open(Path(__file__).resolve().parent / "frax_usdc_exposure_svb.json"))["shares_of_supply_at_pin"]["collateral_ratio"]
e2['dose_post'] = e2['usdc_exposure_pct']*e2['post']
m2 = smf.ols("depeg_pct ~ dose_post + C(token) + C(hours_from_event)", data=e2).fit(
    cov_type='cluster', cov_kwds={'groups': e2['token']})
b,se,p = cluster_t(m2,'dose_post', e2['token'].nunique())
print(f"[EXPAND-2] continuous dose TWFE cluster: b={b:.3f} se={se:.3f} p={p:.4f} N={int(m2.nobs)} G={e2['token'].nunique()}")

# --- Wild cluster bootstrap (Webb 6-pt weights) on EXPAND-1 did_exp ---
def wild_cluster_boot(data, formula, key, gcol, B=9999):
    base_m = smf.ols(formula, data=data).fit()
    bhat = base_m.params[key]
    # restricted model (impose H0: key=0) residuals
    rhs = formula.split('~')[1]
    terms = [t.strip() for t in rhs.split('+') if t.strip()!=key]
    r_formula = formula.split('~')[0] + "~" + " + ".join(terms)
    rm = smf.ols(r_formula, data=data).fit()
    resid = rm.resid.values; fitted = rm.fittedvalues.values
    y = data[formula.split('~')[0].strip()].values
    groups = data[gcol].values; gids = np.unique(groups)
    webb = np.array([-np.sqrt(1.5),-1,-np.sqrt(0.5),np.sqrt(0.5),1,np.sqrt(1.5)])
    X = base_m.model.exog; xnames = base_m.model.exog_names; ki = xnames.index(key)
    se_base = base_m.bse[key]
    t_obs = bhat/se_base
    cnt=0
    import numpy.linalg as la
    XtX_inv = la.pinv(X.T@X)
    for _ in range(B):
        w = {g: webb[np.random.randint(0,6)] for g in gids}
        wv = np.array([w[g] for g in groups])
        ystar = fitted + resid*wv
        bstar = XtX_inv@(X.T@ystar)
        # cluster se for bstar
        u = ystar - X@bstar
        meat = np.zeros((X.shape[1],X.shape[1]))
        for g in gids:
            idx = groups==g; Xg=X[idx]; ug=u[idx]
            sg = Xg.T@ug; meat += np.outer(sg,sg)
        V = XtX_inv@meat@XtX_inv
        se_star = np.sqrt(V[ki,ki])
        t_star = bstar[ki]/se_star
        if abs(t_star)>=abs(t_obs): cnt+=1
    return bhat, t_obs, (cnt+1)/(B+1)
bh,to,pwb = wild_cluster_boot(e1, "depeg_pct ~ did_exp + C(token) + C(hours_from_event)", 'did_exp', 'token', B=4999)
print(f"[EXPAND-1 wild-cluster-boot Webb B=4999] b={bh:.3f} t_obs={to:.3f} p_wcb={pwb:.4f}")

# --- Randomization inference (the CORRECT fix for few treated units): permute treated label across tokens ---
toks = sorted(base['token'].unique())
obs_b = base.groupby('post').apply(lambda d: d.assign().pipe(lambda x:0))  # noop
# RI on USDC-only design: assign 'treated' to each token in turn, recompute DiD beta, rank observed
def did_beta(data, treated_token):
    d = data.copy(); d['tr']=(d['token']==treated_token).astype(int); d['di']=d['tr']*d['post']
    return smf.ols("depeg_pct ~ tr + post + di", data=d).fit().params['di']
real = did_beta(base, 'USDC')
placebo = [did_beta(base, t) for t in toks if t!='USDC']
ri_p = (1+sum(abs(pb)>=abs(real) for pb in placebo))/(1+len(placebo))
print(f"[RANDOMIZATION INFERENCE, USDC-only] real_b={real:.3f}; placebos={[round(x,2) for x in placebo]}; RI p={ri_p:.3f} (n_placebo={len(placebo)})")
