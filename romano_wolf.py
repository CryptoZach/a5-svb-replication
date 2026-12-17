"""A5 Romano-Wolf bootstrap stepdown multiple-testing correction (pilot).

Per handoff/methods/romano_wolf_stepdown_spec_2026-06-15.md (Phase 1 pilot).

PILOT VERDICT (computed below, surfaced honestly): A5 is the wrong paper for a Romano-Wolf
multiplicity correction, and the pilot establishes WHY. A5 has a single treated unit (USDC),
so (i) cross-sectional permutation inference is resolution-limited to a 1/G = 1/7 = 0.143 floor
and USDC is not even the most extreme token in |DiD effect| (rank 3 of 7, because control
tokens carried large flight-to-quality premia), and (ii) any cluster-robust or wild-cluster
statistic on a treated coefficient is fragile with one treated cluster (MacKinnon and Webb).
The paper already uses randomization inference and Conley-Taber for exactly this reason; the
pilot validates that choice. There is no well-posed cluster-robust multiple-testing family in
A5. The Romano-Wolf payoff is at B2 (52 cross-sectional units, a coherent single-null family).

What the pilot therefore delivers:
  1. A reusable Romano-Wolf stepdown core (rw_stepdown) + Bonferroni + Holm, that ports
     unchanged to B2, VALIDATED on synthetic families with known limits (independence ->
     Sidak/Bonferroni; full dependence -> raw; monotonicity; m=1 degeneracy; seed stability).
  2. The baseline-DiD inference triangulation on real A5 data: cluster-t vs token randomization
     inference vs Webb wild-cluster bootstrap, showing the cross-sectional DiD does not support
     significance once G=7 (and a single treated cluster) is taken seriously.
  3. An honest record of the degenerate event-study-horizon family (single treated unit ->
     per-horizon coefficients exactly identified -> se collapses), documented not buried.

Run from replication/:  python3 romano_wolf.py
"""
import pandas as pd, numpy as np, json, warnings
from scipy import stats
import statsmodels.formula.api as smf
from pathlib import Path
warnings.filterwarnings("ignore")

SEED = 2026
HERE = Path(__file__).resolve().parent
DATA = HERE / "data" / "svb_did_panel_hourly.csv"
if not DATA.exists():
    DATA = HERE.parent / "working" / "inference_audit_2026-06-08" / "svb_did_panel_hourly.csv"
EVENT = pd.Timestamp("2023-03-10 21:00:00")
B_BOOT = 9999
WEBB = np.array([-np.sqrt(1.5), -1.0, -np.sqrt(0.5), np.sqrt(0.5), 1.0, np.sqrt(1.5)])  # six-point


# ===================== reusable Romano-Wolf core (ports to B2) =====================
def rw_stepdown(obs_abs, draws_abs, plus_one=False):
    """Romano-Wolf single-step-down adjusted p-values controlling FWER under arbitrary
    dependence captured by the resampling.

    obs_abs   : (m,) observed |studentized statistic| per hypothesis.
    draws_abs : (n_draws, m) resampled |studentized statistic| under the joint null. For exact
                permutation the observed unit is one row, so the min achievable p is 1/n_draws.
    plus_one  : (1+count)/(1+n) bootstrap convention (avoids p=0); else count/n.
    Returns (m,) adjusted p, monotone non-decreasing in observed-statistic rank.
    """
    obs_abs = np.asarray(obs_abs, float); draws_abs = np.asarray(draws_abs, float)
    n, m = draws_abs.shape
    order = np.argsort(-obs_abs); padj = np.empty(m); prev = 0.0
    for k in range(m):
        active = order[k:]
        maxstat = draws_abs[:, active].max(axis=1)
        j = order[k]; count = int((maxstat >= obs_abs[j]).sum())
        p = (1 + count) / (1 + n) if plus_one else count / n
        p = max(p, prev); padj[j] = p; prev = p
    return padj


def bonferroni(praw):
    praw = np.asarray(praw, float); return np.minimum(1.0, praw * len(praw))


def holm(praw):
    praw = np.asarray(praw, float); m = len(praw)
    order = np.argsort(praw); padj = np.empty(m); prev = 0.0
    for k, j in enumerate(order):
        p = min(1.0, (m - k) * praw[j]); p = max(p, prev); padj[j] = p; prev = p
    return padj


# ===================== A5 data + DiD =====================
def load_pref():
    panel = pd.read_csv(DATA, parse_dates=['timestamp'])
    pc = panel[~panel['token'].isin(['MIM', 'LUSD'])].copy()
    pc = pc[~((pc['token'] == 'USDC') & (pc['price'] < 0.80))]
    pn = pc[(pc['timestamp'] >= EVENT - pd.Timedelta(hours=72)) &
            (pc['timestamp'] <= EVENT + pd.Timedelta(hours=72))].dropna(subset=['depeg_pct'])
    return pn[pn['token'] != 'BUSD'].copy()


def did_fit(tt, data):
    d = data.copy(); d['tr'] = (d['token'] == tt).astype(int); d['di'] = d['tr'] * d['post']
    m = smf.ols("depeg_pct ~ tr + post + di", data=d).fit(
        cov_type='cluster', cov_kwds={'groups': d['token']})
    return m.params['di'], m.bse['di']


def cluster_se(X, resid, groups, beta_idx):
    Xv = np.asarray(X, float); XtX_inv = np.linalg.inv(Xv.T @ Xv)
    meat = np.zeros((Xv.shape[1], Xv.shape[1]))
    for g in np.unique(groups):
        Xg = Xv[groups == g]; ug = resid[groups == g]; s = Xg.T @ ug; meat += np.outer(s, s)
    G = len(np.unique(groups)); n, k = Xv.shape
    adj = (G / (G - 1)) * ((n - 1) / (n - k))
    V = adj * XtX_inv @ meat @ XtX_inv
    return np.sqrt(np.diag(V))[beta_idx]


# ===================== synthetic validation of the RW core (known limits) =====================
def synthetic_validation(rng):
    """Validate rw_stepdown against the two limits with known answers.
    Independence: RW(top) approximates the Sidak value 1-(1-p_raw)^m, and RW <= Bonferroni.
    Full dependence (identical statistics): RW == raw (no multiplicity penalty).
    """
    B, m = 40000, 10
    # independence limit
    draws = np.abs(rng.standard_normal((B, m)))
    obs = np.abs(stats.norm.ppf(1 - np.linspace(0.01, 0.20, m) / 2))  # spread of observed |z|
    raw = np.array([(1 + (draws[:, j] >= obs[j]).sum()) / (1 + B) for j in range(m)])
    rw = rw_stepdown(obs, draws, plus_one=True)
    bonf = bonferroni(raw)
    top = int(np.argmax(obs))
    sidak_top = 1 - (1 - raw[top]) ** m
    indep = {'raw_le_rw': bool(np.all(raw <= rw + 1e-9)),
             'rw_le_bonferroni': bool(np.all(rw <= bonf + 1e-9)),
             'rw_top_vs_sidak_absdiff': round(float(abs(rw[top] - sidak_top)), 3),
             'rw_top': round(float(rw[top]), 4), 'bonferroni_top': round(float(bonf[top]), 4)}
    # full-dependence limit: every hypothesis carries the identical statistic
    base = np.abs(rng.standard_normal((B, 1)))
    draws_fd = np.repeat(base, m, axis=1)
    obs_fd = np.full(m, 1.8)
    raw_fd = (1 + (base[:, 0] >= 1.8).sum()) / (1 + B)
    rw_fd = rw_stepdown(obs_fd, draws_fd, plus_one=True)
    fulldep = {'rw_equals_raw': bool(np.allclose(rw_fd, raw_fd, atol=1e-9)),
               'rw_value': round(float(rw_fd[0]), 4), 'raw_value': round(float(raw_fd), 4)}
    # monotonicity + m=1 degeneracy on the independence family
    o = np.argsort(-obs)
    mono = bool(np.all(np.diff(rw[o]) >= -1e-12))
    rw1 = rw_stepdown(obs[[top]], draws[:, [top]], plus_one=True)[0]
    m1 = bool(abs(rw1 - raw[top]) < 1e-12)
    # seed stability
    draws2 = np.abs(np.random.default_rng(SEED + 7).standard_normal((B, m)))
    rw2 = rw_stepdown(obs, draws2, plus_one=True)
    return {'independence_limit': indep, 'full_dependence_limit': fulldep,
            'monotone': mono, 'm1_degeneracy': m1,
            'seed_stability_max_p_diff': round(float(np.max(np.abs(rw - rw2))), 4)}


# ===================== main =====================
def main():
    rng = np.random.default_rng(SEED)
    pref = load_pref()
    TOKS = sorted(pref['token'].unique()); G = len(TOKS)
    out = {'meta': {'tokens': TOKS, 'G': G, 'N': int(len(pref)),
                    'n_treated_units': 1, 'exact_perm_floor': round(1 / G, 4),
                    'seed': SEED, 'B_boot': B_BOOT}}

    # ---- anchor reproduction (must match results_2026-06-08.json) ----
    b_did, se_did = did_fit('USDC', pref)
    p_clusterT = 2 * stats.t.sf(abs(b_did / se_did), df=G - 1)
    eff = {t: did_fit(t, pref)[0] for t in TOKS}
    ri_p = sum(abs(v) >= abs(eff['USDC']) for v in eff.values()) / len(eff)
    usdc_rank = sorted(TOKS, key=lambda t: -abs(eff[t])).index('USDC') + 1
    anchors = {'baseline_beta': round(b_did, 3), 'baseline_se': round(se_did, 3),
               'baseline_p_clusterT': round(p_clusterT, 4), 'ri_p': round(ri_p, 3),
               'usdc_abs_rank': usdc_rank, 'per_token_did': {t: round(eff[t], 3) for t in TOKS}}
    anchors['anchor_check_passes'] = bool(
        abs(b_did - (-1.7)) < 0.05 and abs(se_did - 0.659) < 0.02 and
        abs(p_clusterT - 0.0417) < 0.01 and abs(ri_p - 0.429) < 0.01 and usdc_rank == 3)
    out['anchors'] = anchors

    # ---- baseline DiD inference triangulation (single hypothesis, three routes) ----
    dd = pref.copy(); dd['di'] = dd['treated'] * dd['post']
    Xd = pd.concat([pd.Series(1.0, index=dd.index, name='const'),
                    dd['treated'].astype(float), dd['post'].astype(float),
                    dd['di'].astype(float)], axis=1)
    Xdv = Xd.values; gd = dd['token'].values
    Md = np.linalg.inv(Xdv.T @ Xdv) @ Xdv.T
    Xdr = Xd[['const', 'treated', 'post']].values
    bdr = np.linalg.lstsq(Xdr, dd['depeg_pct'].values, rcond=None)[0]
    yhat_dr = Xdr @ bdr; udr = dd['depeg_pct'].values - yhat_dr
    t_obs = b_did / se_did; uniqd = np.unique(gd); cnt = 0
    for _ in range(B_BOOT):
        wg = {g: WEBB[rng.integers(0, 6)] for g in uniqd}
        w = np.array([wg[g] for g in gd])
        ystar = yhat_dr + udr * w
        bstar = Md @ ystar
        rstar = ystar - Xdv @ bstar
        if abs(bstar[3] / cluster_se(Xdv, rstar, gd, 3)) >= abs(t_obs):
            cnt += 1
    p_wcb = (1 + cnt) / (1 + B_BOOT)
    out['baseline_did_triangulation'] = {
        'cluster_t_p': round(p_clusterT, 4), 'token_RI_p': round(ri_p, 3),
        'wild_cluster_bootstrap_p': round(p_wcb, 4),
        'reading': ('the cluster-t (G-1=6 df) reports %.3f, but the assumption-free token '
                    'randomization inference reports %.3f (USDC ranks %d of %d in |effect|; '
                    'control tokens carried large flight-to-quality premia), and the Webb '
                    'wild-cluster bootstrap reports %.3f. With a single treated cluster even the '
                    'bootstrap is fragile (MacKinnon and Webb), so the RI is the trustworthy '
                    'route: the cross-sectional DiD is not significant. A5 identification rests '
                    'on the time-series FDIC structural break (chow p = 0.00121, not subject to '
                    'the cross-sectional floor), the synthetic-control magnitude (USDC post/pre '
                    'ratio 168.7 vs max placebo 11.4), and the mechanism evidence.'
                    % (p_clusterT, ri_p, usdc_rank, G, p_wcb))}

    # ---- reusable RW core validation (synthetic; known limits) ----
    out['rw_core_validation'] = synthetic_validation(rng)

    # ---- honest record of the ill-posed event-study family ----
    out['ill_posed_event_study_family'] = {
        'why': ('with a single treated unit and token fixed effects, each per-horizon '
                'treated x event-time coefficient is exactly identified off essentially one '
                'cluster, so the cluster-robust se collapses toward zero and the studentized '
                'statistic diverges (observed |t| ~ 1e15). Per-horizon cluster-robust inference '
                'is not well-defined here, and the paper does not make per-horizon significance '
                'claims; the event study supports a shape-and-timing argument, reported via the '
                'placebo-permutation envelope in phase2_inference.py, not a horizon FWER family.'),
        'disposition': 'dropped from the RW family as ill-posed; documented, not buried.'}

    out['verdict'] = (
        'A5 is single-treated-unit randomization-inference territory, not multiplicity-correction '
        'territory. The reusable RW core is validated (see rw_core_validation) and ready to port '
        'to B2, where 52 cross-sectional units and a coherent single-null family make Romano-Wolf '
        'the right tool. This confirms the (c) target evaluation.')

    # ---- acceptance gate ----
    v = out['rw_core_validation']
    gate = {'anchor_check': anchors['anchor_check_passes'],
            'indep_raw_le_rw': v['independence_limit']['raw_le_rw'],
            'indep_rw_le_bonferroni': v['independence_limit']['rw_le_bonferroni'],
            'fulldep_rw_equals_raw': v['full_dependence_limit']['rw_equals_raw'],
            'monotone': v['monotone'], 'm1_degeneracy': v['m1_degeneracy']}
    gate['ALL_PASS'] = all(gate.values())
    out['acceptance_gate'] = gate

    print(json.dumps(out, indent=1, default=str))
    json.dump(out, open(HERE / "rw_results.json", "w"), indent=1, default=str)
    print("\nrw_results.json written; ALL_PASS =", gate['ALL_PASS'])
    if not gate['ALL_PASS']:
        raise SystemExit(f"GATE FAIL: Romano-Wolf pilot acceptance gate failed: {gate}")


if __name__ == "__main__":
    main()
