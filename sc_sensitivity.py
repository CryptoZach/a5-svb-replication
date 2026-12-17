#!/usr/bin/env python3
"""A5 Phase D, Task D3: synthetic-control sensitivity suite (referee M6).

Replicates the archive SC construction (master_analysis.py section 8) exactly,
then runs: (1) leave-one-out donor drops with reduced-pool permutation,
(2) per-placebo pre-RMSPE table for the of-record 5-unit permutation,
(3) alternative level statistic (post-period mean absolute gap) permutation.

Panel-clean rules (exact archive recipe):
  drop MIM/LUSD; drop USDC rows with price<0.80; window = SVB event
  (2023-03-10 21:00 UTC) +/- 72h; dropna depeg_pct; wide matrix on
  hours_from_event x token for USDC + donors [USDT,GUSD,USDP,TUSD],
  dropna across columns. Pre = hours<0; post = hours>=0.
SC fit: SLSQP, non-negative weights summing to 1, equal-weight start,
  loss = mean squared pre-period gap. Placebo convention: treated donor's
  pool = the other donors, USDC always excluded from placebo pools.
"""
import json
import numpy as np
import pandas as pd
from scipy import optimize

np.random.seed(2026)

DATA = "svb_did_panel_hourly.csv"
OUT = str(__import__("pathlib").Path(__file__).resolve().parent / "sc_sensitivity.json")

# ---------- Load + clean (exact archive recipe) ----------
panel = pd.read_csv(DATA, parse_dates=["timestamp"])
pc = panel[~panel["token"].isin(["MIM", "LUSD"])].copy()
pc = pc[~((pc["token"] == "USDC") & (pc["price"] < 0.80))]
EVENT = pd.Timestamp("2023-03-10 21:00:00")
pn = pc[(pc["timestamp"] >= EVENT - pd.Timedelta(hours=72))
        & (pc["timestamp"] <= EVENT + pd.Timedelta(hours=72))].dropna(subset=["depeg_pct"])

DONORS = ["USDT", "GUSD", "USDP", "TUSD"]
wide = (pn[pn["token"].isin(["USDC"] + DONORS)]
        .pivot_table(index="hours_from_event", columns="token", values="depeg_pct")
        .dropna())
pre = wide[wide.index < 0]


def sc_fit(treated_col, donor_cols, pre_df, full_df):
    """Exact replica of master_analysis.py sc_fit."""
    Y0 = pre_df[donor_cols].values
    y1 = pre_df[treated_col].values
    n = len(donor_cols)

    def loss(w):
        return np.mean((y1 - Y0 @ w) ** 2)

    cons = [{"type": "eq", "fun": lambda w: w.sum() - 1}]
    bnds = [(0, 1)] * n
    res = optimize.minimize(loss, np.ones(n) / n, bounds=bnds,
                            constraints=cons, method="SLSQP")
    w = res.x
    synth = full_df[donor_cols].values @ w
    gap = full_df[treated_col].values - synth
    pre_mask = full_df.index < 0
    post_mask = full_df.index >= 0
    rpre = float(np.sqrt(np.mean(gap[pre_mask] ** 2)))
    rpost = float(np.sqrt(np.mean(gap[post_mask] ** 2)))
    ratio = rpost / rpre if rpre > 0 else np.nan
    post_mag = float(np.mean(np.abs(gap[post_mask])))  # level statistic
    return w, gap, rpre, rpost, ratio, post_mag


pre_cov = (pn[pn["token"].isin(["USDC"] + DONORS)]
           .loc[lambda d: d["hours_from_event"] < 0]
           .groupby("token")["hours_from_event"].nunique().to_dict())
OUT_J = {"panel": {"n_hours_wide": int(len(wide)),
                   "n_pre_hours": int(len(pre)),
                   "n_post_hours": int(len(wide) - len(pre)),
                   "pre_event_hourly_coverage_of_72": {k: int(v) for k, v in pre_cov.items()},
                   "note": ("Common pre-window is only 6 hours because thin-volume "
                            "donors lack hourly observations; dropna() across the "
                            "5-column wide matrix keeps only jointly-observed hours.")}}

# ---------- 0. Baseline replication ----------
w, gap, rpre, rpost, ratio, post_mag = sc_fit("USDC", DONORS, pre, wide)
base_stats = {}
for d in DONORS:
    dd = [x for x in DONORS if x != d]
    _, _, p_rpre, p_rpost, p_ratio, p_mag = sc_fit(d, dd, pre, wide)
    base_stats[d] = {"pre_rmspe": round(p_rpre, 4), "post_rmspe": round(p_rpost, 4),
                     "ratio": round(p_ratio, 2), "post_mean_abs_gap": round(p_mag, 4)}
base_stats["USDC"] = {"pre_rmspe": round(rpre, 4), "post_rmspe": round(rpost, 4),
                      "ratio": round(ratio, 2), "post_mean_abs_gap": round(post_mag, 4)}
ratios = {u: base_stats[u]["ratio"] for u in base_stats}
sc_p = sum(1 for v in ratios.values() if v >= ratios["USDC"]) / len(ratios)
OUT_J["baseline_replication"] = {
    "donor_weights": {DONORS[i]: round(float(w[i]), 3) for i in range(len(DONORS))},
    "rmspe_pre": round(rpre, 3), "rmspe_post": round(rpost, 3),
    "post_pre_ratio_usdc": round(ratio, 2),
    "placebo_ratios": {k: round(v, 2) for k, v in ratios.items()},
    "sc_placebo_p": round(sc_p, 3),
    "matches_of_record": bool(
        abs(ratio - 168.66) < 0.01 and abs(rpre - 0.029) < 0.001
        and abs(float(w[0]) - 0.84) < 0.005),
}

# ---------- 1. Leave-one-out donor drops ----------
loo = {}
for drop in DONORS:
    pool = [d for d in DONORS if d != drop]
    lw, lgap, lrpre, lrpost, lratio, lmag = sc_fit("USDC", pool, pre, wide)
    # reduced-pool permutation: units = USDC + pool; each pool donor fit on
    # the other pool donors (USDC excluded), per archive convention
    red_ratios = {"USDC": lratio}
    red_mags = {"USDC": lmag}
    for d in pool:
        dd = [x for x in pool if x != d]
        _, _, _, _, rr, mm = sc_fit(d, dd, pre, wide)
        red_ratios[d] = rr
        red_mags[d] = mm
    n_units = len(red_ratios)
    rank_ratio = sorted(red_ratios, key=lambda k: -red_ratios[k]).index("USDC") + 1
    rank_mag = sorted(red_mags, key=lambda k: -red_mags[k]).index("USDC") + 1
    loo[drop] = {
        "pool": pool,
        "weights": {pool[i]: round(float(lw[i]), 3) for i in range(len(pool))},
        "pre_rmspe": round(lrpre, 4), "post_rmspe": round(lrpost, 4),
        "post_pre_ratio": round(lratio, 2),
        "post_mean_abs_gap": round(lmag, 4),
        "reduced_pool_placebo_ratios": {k: round(v, 2) for k, v in red_ratios.items()},
        "usdc_rank_on_ratio": rank_ratio,
        "usdc_extreme_on_ratio": rank_ratio == 1,
        "reduced_pool_placebo_mean_abs_gaps": {k: round(v, 4) for k, v in red_mags.items()},
        "usdc_rank_on_mean_abs_gap": rank_mag,
        "perm_p_ratio": round(rank_ratio / n_units, 3),
        "perm_p_floor": round(1 / n_units, 3),
    }
OUT_J["leave_one_out"] = loo

# ---------- 2. Per-placebo pre-RMSPE table (5-unit permutation) ----------
OUT_J["per_unit_table_full_pool"] = base_stats
OUT_J["pre_rmspe_pathology_note"] = (
    "Denominator pathology runs in USDC's favor: USDC's pre-RMSPE (0.029, fit over "
    "only 6 common pre hours, USDC pre-sd 0.035) is 6x to 18x SMALLER than every "
    "placebo's (USDT 0.181, GUSD 0.454, USDP 0.531, TUSD 0.503), so USDC's 168.66 "
    "ratio is inflated by a near-zero denominator as much as by its large post gap. "
    "Post-RMSPE levels are far closer: USDC 4.90 vs GUSD 4.29. The level statistic "
    "in section 3 removes the denominator entirely.")

# ---------- 3. Alternative statistic: post-period mean absolute gap ----------
mags = {u: base_stats[u]["post_mean_abs_gap"] for u in base_stats}
rank_mag_full = sorted(mags, key=lambda k: -mags[k]).index("USDC") + 1
OUT_J["alternative_statistic"] = {
    "statistic": "post-period mean absolute gap (pp), 5-unit permutation",
    "values": mags,
    "usdc_rank": rank_mag_full,
    "perm_p": round(rank_mag_full / len(mags), 3),
    "perm_p_floor": round(1 / len(mags), 3),
    "usdc_to_nearest_placebo_multiple": round(
        mags["USDC"] / max(v for k, v in mags.items() if k != "USDC"), 1),
}

with open(OUT, "w") as f:
    json.dump(OUT_J, f, indent=1, default=str)
print(json.dumps(OUT_J, indent=1, default=str))
if not OUT_J["baseline_replication"]["matches_of_record"]:
    raise SystemExit("GATE FAIL: synthetic-control baseline does not match the of-record values (ratio 168.66, pre-RMSPE 0.029, USDT weight 0.84)")
