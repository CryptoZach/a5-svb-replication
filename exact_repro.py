import pandas as pd, numpy as np
from scipy import stats
import statsmodels.formula.api as smf

panel = pd.read_csv("svb_did_panel_hourly.csv", parse_dates=['timestamp'])
panel_clean = panel[~panel['token'].isin(['MIM','LUSD'])].copy()
panel_clean = panel_clean[~((panel_clean['token']=='USDC') & (panel_clean['price']<0.80))]
EVENT = pd.Timestamp("2023-03-10 21:00:00")
lo, hi = EVENT - pd.Timedelta(hours=72), EVENT + pd.Timedelta(hours=72)
panel_narrow = panel_clean[(panel_clean['timestamp']>=lo) & (panel_clean['timestamp']<=hi)]
dt_pref = panel_narrow[panel_narrow['token']!='BUSD'].dropna(subset=['depeg_pct']).copy()

def fe_ols_cluster(data, formula, gcol):
    m = smf.ols(formula, data=data).fit(cov_type='cluster', cov_kwds={'groups': data[gcol]})
    G = data[gcol].nunique()
    beta = m.params['treated:post'] if 'treated:post' in m.params else m.params.get('did')
    se   = m.bse['treated:post'] if 'treated:post' in m.bse else m.bse.get('did')
    # fixest small-cluster inference: t with df = G-1
    t = beta/se
    p_GM1 = 2*stats.t.sf(abs(t), df=G-1)
    return beta, se, t, G, p_GM1, int(m.nobs)

b,se,t,G,p,N = fe_ols_cluster(dt_pref, "depeg_pct ~ treated*post", 'token')
print("=== EXACT preferred (Spec D) replication ===")
print(f"  tokens in dt_pref: {sorted(dt_pref['token'].unique())} (G={G})")
print(f"  beta={b:.4f}  SE={se:.4f}  t={t:.3f}  df={G-1}  p={p:.4f}  N={N}")
# Gate: the v2 committed-panel headline (manuscript of record now PAPER.md; the former PAPER_v2_2026-06-08.md was folded into PAPER.md 2026-06-19).
print(f"  V2 COMMITTED-PANEL HEADLINE: beta=-1.6997, p=0.0417, N=860")
print(f"  MATCH: beta {'YES' if abs(b+1.6997)<0.005 else 'NO'}, p {'YES' if abs(p-0.0417)<0.002 else 'NO'}, N {'YES' if N==860 else 'NO ('+str(N)+' vs 860)'}")
# Provenance comparison only (NOT a gate): the frozen 2026-03-31 of-record run
# (of_record_provenance/estimate_corrected.R on the non-byte-preserved 869-row panel).
print(f"  FROZEN OF-RECORD PROVENANCE (comparison line, not a gate): beta=-1.600, p=0.043, N=869")
if not (abs(b+1.6997)<0.005 and abs(p-0.0417)<0.002 and N==860):
    raise SystemExit("GATE FAIL: exact_repro did not reproduce the v2 committed-panel headline (beta -1.6997, p 0.0417, N 860)")
