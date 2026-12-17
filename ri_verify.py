import pandas as pd, numpy as np
import statsmodels.formula.api as smf
from itertools import combinations
panel = pd.read_csv("svb_did_panel_hourly.csv", parse_dates=['timestamp'])
pc = panel[~panel['token'].isin(['MIM','LUSD'])].copy()
pc = pc[~((pc['token']=='USDC') & (pc['price']<0.80))]
EVENT = pd.Timestamp("2023-03-10 21:00:00")
pn = pc[(pc['timestamp']>=EVENT-pd.Timedelta(hours=72)) & (pc['timestamp']<=EVENT+pd.Timedelta(hours=72))].dropna(subset=['depeg_pct'])
base = pn[pn['token']!='BUSD'].copy()
toks = sorted(base['token'].unique())

def did_beta(tt):
    d=base.copy(); d['tr']=(d['token']==tt).astype(int); d['di']=d['tr']*d['post']
    return smf.ols("depeg_pct ~ tr + post + di", data=d).fit().params['di']

betas = {t: did_beta(t) for t in toks}
real = betas['USDC']
rank = sorted(toks, key=lambda t: -abs(betas[t]))
ri_p = (sum(abs(betas[t])>=abs(real) for t in toks))/len(toks)
print(f"Tokens (G={len(toks)}): {toks}")
print("per-token placebo DiD betas (abs-ranked):")
for i,t in enumerate(rank,1):
    print(f"  {i}. {t}: {betas[t]:+.3f}{'   <-- USDC (the real treated)' if t=='USDC' else ''}")
print(f"\nUSDC real beta = {real:.3f}; abs-rank = {rank.index('USDC')+1} of {len(toks)}")
print(f"Randomization-inference p = {ri_p:.3f}  (= {sum(abs(betas[t])>=abs(real) for t in toks)}/{len(toks)})")
print(f"MINIMUM achievable RI p with {len(toks)} tokens = 1/{len(toks)} = {1/len(toks):.3f}  --> p<0.05 is STRUCTURALLY UNREACHABLE")
