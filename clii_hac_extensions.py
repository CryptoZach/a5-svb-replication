"""A5 CLII score-set sensitivity (referee M3) + HAC joint Wald at +49 (referee M4).

Added in the 2026-06-10 reframe cycle; numbers printed in Sections 6.2 and 7.3.

Mirrors of_record_provenance/estimate_corrected.R panel-clean rules:
  1. drop MIM, LUSD
  2. drop USDC rows with price < 0.80
CLII full-panel spec (frozen): depeg_pct ~ clii:post | token + timestamp, cluster ~token
  (fixest defaults: SE scaled by (N-1)/(N-K) * G/(G-1); p from t with df = G-1)
CLII narrow spec (frozen): depeg_pct ~ clii*post, +-72h window, cluster ~token, df = G-1
Segmented regression (master_analysis.py section 3): USDC post-event, depeg_pct ~ t + post_fdic + t_fdic,
  HAC (Newey-West, maxlag 5); joint Wald on (post_fdic, t_fdic); classical SSR F cross-check.
"""
import pandas as pd, numpy as np, json
import warnings
# scoped suppression: per-bin dummy construction triggers pandas PerformanceWarning only
warnings.filterwarnings("ignore", category=Warning, module="statsmodels")
from scipy import stats
import statsmodels.formula.api as smf

DATA = "svb_did_panel_hourly.csv"  # run from data/ per README: cd data && python3 ../clii_hac_extensions.py
from pathlib import Path
OUT = str(Path(__file__).resolve().parent / "clii_hac_results.json")
R = {}

panel = pd.read_csv(DATA, parse_dates=['timestamp'])
pc = panel[~panel['token'].isin(['MIM', 'LUSD'])].copy()
pc = pc[~((pc['token'] == 'USDC') & (pc['price'] < 0.80))]
EVENT = pd.Timestamp("2023-03-10 21:00:00")
FDIC = pd.Timestamp("2023-03-12 22:00:00")  # of-record v2 anchor, +49 bin

TABLE1 = {'USDC': 0.92, 'USDT': 0.52, 'BUSD': 0.88, 'DAI': 0.15, 'FRAX': 0.08,
          'GUSD': 0.82, 'USDP': 0.85, 'TUSD': 0.55, 'MIM': 0.05, 'LUSD': 0.10}

R['panel_meta'] = {
    'raw_rows': int(len(panel)),
    'clean_rows': int(len(pc)),
    'clean_tokens': sorted(pc['token'].unique()),
    'committed_clii_nonnull_tokens': sorted(pc.dropna(subset=['clii'])['token'].unique()),
}

def clii_full(df, label):
    """Frozen full-panel spec: clii:post | token + timestamp FE, cluster ~token, t df=G-1."""
    d = df.dropna(subset=['depeg_pct', 'clii_use']).copy()
    d['clii_post'] = d['clii_use'] * d['post']
    m = smf.ols("depeg_pct ~ clii_post + C(token) + C(timestamp)", data=d).fit(
        cov_type='cluster', cov_kwds={'groups': d['token']}, use_t=False)
    G = d['token'].nunique()
    b, se = m.params['clii_post'], m.bse['clii_post']
    p = 2 * stats.t.sf(abs(b / se), df=G - 1)
    return {'spec': 'depeg_pct ~ clii:post | token + timestamp(hour) FE; cluster ~token; t df=G-1',
            'label': label, 'beta': round(b, 4), 'se': round(se, 4), 't': round(b / se, 3),
            'p_clusterT': round(p, 4), 'N': int(m.nobs), 'G': G,
            'tokens': sorted(d['token'].unique())}

def clii_narrow(df, label):
    """Frozen narrow spec: clii*post OLS, +-72h, cluster ~token, t df=G-1."""
    d = df[(df['timestamp'] >= EVENT - pd.Timedelta(hours=72)) &
           (df['timestamp'] <= EVENT + pd.Timedelta(hours=72))].dropna(subset=['depeg_pct', 'clii_use']).copy()
    d['clii_post'] = d['clii_use'] * d['post']
    m = smf.ols("depeg_pct ~ clii_use + post + clii_post", data=d).fit(
        cov_type='cluster', cov_kwds={'groups': d['token']}, use_t=False)
    G = d['token'].nunique()
    b, se = m.params['clii_post'], m.bse['clii_post']
    p = 2 * stats.t.sf(abs(b / se), df=G - 1)
    return {'spec': 'depeg_pct ~ clii*post OLS, +-72h; cluster ~token; t df=G-1',
            'label': label, 'beta': round(b, 4), 'se': round(se, 4), 't': round(b / se, 3),
            'p_clusterT': round(p, 4), 'N': int(m.nobs), 'G': G}

# ---- (a) 4 canonical-score tokens, committed clii column (baseline check vs frozen -4.89/p=0.082)
d4 = pc.copy(); d4['clii_use'] = d4['clii']
R['clii_4token_full'] = clii_full(d4, '4 canonical tokens (committed clii column)')
R['clii_4token_narrow'] = clii_narrow(d4, '4 canonical tokens (committed clii column)')

# ---- (b) all 8 main-panel tokens, Table 1 scores
d8 = pc.copy(); d8['clii_use'] = d8['token'].map(TABLE1)
R['clii_8token_full'] = clii_full(d8, '8 tokens (Table 1 scores)')
R['clii_8token_narrow'] = clii_narrow(d8, '8 tokens (Table 1 scores)')

# ---- (c) 8-token set excluding BUSD (7 tokens), Table 1 scores
d7 = pc[pc['token'] != 'BUSD'].copy(); d7['clii_use'] = d7['token'].map(TABLE1)
R['clii_7token_exBUSD_full'] = clii_full(d7, '7 tokens ex-BUSD (Table 1 scores)')
R['clii_7token_exBUSD_narrow'] = clii_narrow(d7, '7 tokens ex-BUSD (Table 1 scores)')

# ---- sanity: of-record DiD col D on committed panel (expect -1.70, SE 0.659, p 0.0417, N 860)
pn = pc[(pc['timestamp'] >= EVENT - pd.Timedelta(hours=72)) &
        (pc['timestamp'] <= EVENT + pd.Timedelta(hours=72))].dropna(subset=['depeg_pct'])
pref = pn[pn['token'] != 'BUSD'].copy()
mb = smf.ols("depeg_pct ~ treated*post", data=pref).fit(cov_type='cluster', cov_kwds={'groups': pref['token']}, use_t=False)
Gb = pref['token'].nunique()
bb, seb = mb.params['treated:post'], mb.bse['treated:post']
R['sanity_did_colD'] = {'beta': round(bb, 3), 'se': round(seb, 3),
                        'p_clusterT': round(2 * stats.t.sf(abs(bb / seb), df=Gb - 1), 4),
                        'N': int(mb.nobs), 'G': Gb}

# ---- (3) Segmented regression at +49 with HAC joint Wald
u = pn[pn['token'] == 'USDC'].sort_values('timestamp').copy()
upost = u[u['timestamp'] >= EVENT].copy()
upost['t'] = (upost['timestamp'] - EVENT).dt.total_seconds() / 3600
upost['post_fdic'] = (upost['timestamp'] >= FDIC).astype(int)
upost['t_fdic'] = upost['t'] * upost['post_fdic']

mc = smf.ols("depeg_pct ~ t + post_fdic + t_fdic", data=upost).fit(cov_type='HAC', cov_kwds={'maxlags': 5})
wald_F = mc.wald_test('(post_fdic = 0), (t_fdic = 0)', use_f=True, scalar=True)
wald_chi2 = mc.wald_test('(post_fdic = 0), (t_fdic = 0)', use_f=False, scalar=True)

m_restr = smf.ols("depeg_pct ~ t", data=upost).fit()
m_full = smf.ols("depeg_pct ~ t + post_fdic + t_fdic", data=upost).fit()
fstat = ((m_restr.ssr - m_full.ssr) / 2) / (m_full.ssr / (m_full.nobs - 4))
chow_p = stats.f.sf(fstat, 2, m_full.nobs - 4)

fw = mc.wald_test('(post_fdic = 0), (t_fdic = 0)', use_f=True)
R['hac_joint_wald_plus49'] = {
    'spec': 'USDC post-event (+0..+72h), depeg_pct ~ t + post_fdic + t_fdic; break at FDIC = 2023-03-12 22:00 UTC (hour +49); HAC Newey-West maxlag 5',
    'N': int(mc.nobs),
    'hac_level_shift_beta': round(mc.params['post_fdic'], 3), 'hac_level_shift_p': round(mc.pvalues['post_fdic'], 4),
    'hac_slope_change_beta': round(mc.params['t_fdic'], 4), 'hac_slope_change_p': round(mc.pvalues['t_fdic'], 4),
    'hac_joint_F': round(float(wald_F.statistic), 3), 'hac_joint_F_df': [2, int(mc.df_resid)],
    'hac_joint_F_p': round(float(wald_F.pvalue), 6),
    'hac_joint_chi2': round(float(wald_chi2.statistic), 3), 'hac_joint_chi2_df': 2,
    'hac_joint_chi2_p': round(float(wald_chi2.pvalue), 6),
    'classical_joint_F': round(float(fstat), 2), 'classical_joint_F_df': [2, int(m_full.nobs - 4)],
    'classical_joint_F_p': float(f"{chow_p:.3e}"),
}

# ---- (3b) The same regression centred at the break (v3.7): (t - 49) x post_fdic in place of t x post_fdic, so the
# post_fdic coefficient is the level shift AT hour +49 rather than the intercept gap extrapolated to hour 0. The
# slope change and both joint statistics are invariant to this reparameterization; only the level term moves.
upost['t_fdic_c'] = (upost['t'] - 49) * upost['post_fdic']
mcc = smf.ols("depeg_pct ~ t + post_fdic + t_fdic_c", data=upost).fit(cov_type='HAC', cov_kwds={'maxlags': 5})
mfc = smf.ols("depeg_pct ~ t + post_fdic + t_fdic_c", data=upost).fit()
wcc = mcc.wald_test('(post_fdic = 0), (t_fdic_c = 0)', use_f=True, scalar=True)
R['hac_joint_wald_plus49_centred'] = {
    'spec': 'as hac_joint_wald_plus49, slope-change term centred at the break: depeg_pct ~ t + post_fdic + (t - 49) x post_fdic',
    'N': int(mcc.nobs),
    'pre_break_slope_beta': round(mcc.params['t'], 4),
    'level_shift_at_49_beta': round(mcc.params['post_fdic'], 3),
    'level_shift_at_49_hac_p': round(mcc.pvalues['post_fdic'], 4),
    'level_shift_at_49_classical_p': round(mfc.pvalues['post_fdic'], 4),
    'slope_change_beta': round(mcc.params['t_fdic_c'], 4),
    'slope_change_hac_p': round(mcc.pvalues['t_fdic_c'], 4),
    'slope_change_classical_p': round(mfc.pvalues['t_fdic_c'], 4),
    'hac_joint_F': round(float(wcc.statistic), 3),
    'classical_joint_F': round(float(((m_restr.ssr - mfc.ssr) / 2) / (mfc.ssr / (mfc.nobs - 4))), 2),
}

json.dump(R, open(OUT, "w"), indent=1, default=str)
print(json.dumps(R, indent=1, default=str))
