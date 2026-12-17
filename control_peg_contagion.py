"""A5 control-group peg paths, DAI peg-stability-module linkage, and BUSD-print audit (2026-10-16).

Why this exists. The v3.5 manuscript said GUSD and USDP "held their pegs" during the SVB weekend and
that TUSD and USDP "appreciated" through flight to quality. The committed hourly panel says otherwise,
and so does the cited Federal Reserve note (Du, Sonawane, and Watsky 2025): DAI operated peg stability
modules (PSMs) for USDP and GUSD as well as USDC, so holders could exchange discounted DAI for USDP or
GUSD at par, and both tokens sold off on secondary markets. That link existed before the event, which is
the paper's own assignment rule for code-level dependency, yet the v3.5 coding treated GUSD and USDP as
independent comparison tokens. This script measures the comparison tokens' actual paths and re-estimates
every exhibit whose reading depends on them.

A second defect surfaced while re-estimating Equation (1). The of-record R run
(of_record_provenance/estimate_corrected.R) estimated the code-dependency table (Table 5), the dose-response
table (Table A6), and the narrow-window CLII column (Table A7) on samples that still contained BUSD, which the
manuscript excludes from the preferred sample because of the February 2023 NYDFS order. BUSD carries one
in-window VWAP print of $12.56 (+1,155.7 percent, hour +28), which dominates those three estimates and the
column B control-mean change. This script reproduces each of-record value and then reports it without BUSD.

Sections of the output (all numbers the manuscript cites from this file):
  control_paths            per-token pre/post levels, weekend levels, troughs, co-movement with DAI
  col_d_decomposition      Equation (2) column D as USDC's change minus the pooled comparison change
  col_d_comparison_sets    column D, randomization rank, and Conley-Taber interval under alternative pools
  placebo_reading          what the TUSD and USDP placebo estimates measure
  equation1_code_dependency  Table 5: of-record replication, then BUSD-free original and PSM-complete codings
  col_b_decomposition      the column B "+0.90 control change" with and without the single BUSD print
  dose_response            Table A6 of-record replication and BUSD-free re-estimates (DAI's exposure read from
                           dai_psm_svb_state.json since v3.7; the v3.6 values at 0.329 are kept beside them; FRAX's
                           collateral ratio read from frax_usdc_exposure_svb.json since 2026-11-02, with the v3.7
                           values at FRAX 0.90 kept beside them and three FRAX sensitivities)
  clii_narrow              Table A7 column 2 of-record replication and the same model without BUSD
  synthetic_control_ex_psm synthetic control with the PSM-linked donors (GUSD, USDP) removed
  tusd_backstop            TUSD's level around the hour +49 backstop
Added for v3.8 (2026-12-17; sections 16 to 21 below, after psm_cap_windows; every earlier key is unchanged):
  dai_correlations_common_hours   post-event correlations with DAI on each token's own hours, on one common hour set,
                                  with TUSD's two prints set aside, and under one 5 percent rule for every token
  synthetic_control_ex_psm_identical_hours  the fit without GUSD and USDP on the main fit's 6 pre and 58 post hours,
                                  with both fits' hour masks
  clii_narrow_committed_window    Table A7 columns 3 and 4 (pooled and fixed effects) over the committed window, with
                                  rows by token in both window placements
  dose_response_influence         Table A6 column 1 with USDC, DAI, FRAX, or DAI and FRAX dropped
  clii_published_scores_issuer_clusters  the published-score CLII extension clustered by issuer (five issuers), and
                                  the fit without USDP
  table6_frozen_window            Table 6 columns B to E, row splits and raw decomposition over the frozen run's window,
                                  each checked against of_record_provenance/corrected_log.txt, and the rows the shift moves

Conventions mirror the archive: drop MIM and LUSD; drop USDC rows with price < 0.80; the committed window is
+/-72 hours around 2023-03-10 21:00 UTC; the of-record frozen window is 2023-03-08 02:00 to 2023-03-14 02:00
UTC on the committed panel (README "Panel-of-record note"); OLS with token-clustered standard errors and
t(G-1) p-values; randomization and Conley-Taber exactly as ri_verify.py and phase2_inference.py.

Run (from data/, per README):  cd data && python3 ../control_peg_contagion.py
Writes: control_peg_contagion.json next to this script. Read-only on the data.
"""
import json
from pathlib import Path

import numpy as np
import pandas as pd
import statsmodels.formula.api as smf
from scipy import optimize, stats

OUT = Path(__file__).resolve().parent / "control_peg_contagion.json"
R = {}

panel = pd.read_csv("svb_did_panel_hourly.csv", parse_dates=["timestamp"])
pc = panel[~panel["token"].isin(["MIM", "LUSD"])].copy()
pc = pc[~((pc["token"] == "USDC") & (pc["price"] < 0.80))]
EVENT = pd.Timestamp("2023-03-10 21:00:00")
FROZEN_LO, FROZEN_HI = pd.Timestamp("2023-03-08 02:00:00"), pd.Timestamp("2023-03-14 02:00:00")
pn = pc[(pc["timestamp"] >= EVENT - pd.Timedelta(hours=72)) &
        (pc["timestamp"] <= EVENT + pd.Timedelta(hours=72))].dropna(subset=["depeg_pct"]).copy()
pf = pc[(pc["timestamp"] >= FROZEN_LO) & (pc["timestamp"] <= FROZEN_HI)].dropna(subset=["depeg_pct"]).copy()
pref = pn[pn["token"] != "BUSD"].copy()          # column D pool
PSM_LINKED = ["GUSD", "USDP"]                     # DAI PSM collateral before the event
DISCLOSURE_BIN, BACKSTOP_BIN = 6, 49              # 03:11 UTC Mar 11 -> bin +6; 22:15 UTC Mar 12 -> bin +49


def r(x, k=6):
    return None if x is None or (isinstance(x, float) and np.isnan(x)) else round(float(x), k)


def ols_cluster(formula, d, term):
    """OLS with token-clustered SEs and t(G-1) p, the archive's col D / R fixest convention."""
    m = smf.ols(formula, data=d).fit(cov_type="cluster", cov_kwds={"groups": d["token"]})
    G = d["token"].nunique()
    b, se = m.params[term], m.bse[term]
    return {"beta": r(b), "se": r(se), "p_clusterT_df_Gminus1": r(2 * stats.t.sf(abs(b / se), df=G - 1), 6),
            "N": int(m.nobs), "G": int(G), "r2": r(m.rsquared), "rmse": r(np.sqrt(m.mse_resid), 2),
            "tokens": sorted(d["token"].unique())}


def placebo_beta(tt, d):
    dd = d.copy()
    dd["tr"] = (dd["token"] == tt).astype(int)
    dd["di"] = dd["tr"] * dd["post"]
    return smf.ols("depeg_pct ~ tr + post + di", data=dd).fit().params["di"]


def inference_block(d):
    """Randomization rank (ri_verify.py) and centered Conley-Taber 90% interval (phase2_inference.py)."""
    toks = sorted(d["token"].unique())
    betas = {t: placebo_beta(t, d) for t in toks}
    real = betas["USDC"]
    order = sorted(toks, key=lambda t: -abs(betas[t]))
    out = {"placebo_betas": {t: r(betas[t]) for t in order}, "usdc_abs_rank": order.index("USDC") + 1,
           "G": len(toks), "ri_p": r(sum(abs(betas[t]) >= abs(real) for t in toks) / len(toks)),
           "ri_floor": r(1 / len(toks))}
    pl = np.array([betas[t] for t in toks if t != "USDC"])
    if len(pl) >= 4:
        c = pl - pl.mean()
        qlo, qhi = np.quantile(c, [0.05, 0.95])
        out["conley_taber_90"] = [r(real - qhi, 2), r(real - qlo, 2)]
    else:
        out["conley_taber_90"] = "not computed: fewer than four comparison tokens"
    return out


# ---------- 1. Comparison-token paths ----------
paths = {}
dai = pn[pn["token"] == "DAI"].set_index("hours_from_event")["depeg_pct"]
for t in ["USDC", "DAI", "FRAX", "GUSD", "USDP", "TUSD", "USDT", "BUSD"]:
    d = pn[pn["token"] == t]
    pre, post = d[d["post"] == 0], d[d["post"] == 1]
    wk = post[(post["hours_from_event"] >= DISCLOSURE_BIN) & (post["hours_from_event"] < BACKSTOP_BIN)]
    after = post[post["hours_from_event"] >= BACKSTOP_BIN]
    lo = post.loc[post["price"].idxmin()]
    hi = post.loc[post["price"].idxmax()]
    rec = {"pre_hours": len(pre), "post_hours": len(post),
           "pre_mean_pct": r(pre["depeg_pct"].mean()), "post_mean_pct": r(post["depeg_pct"].mean()),
           "post_median_pct": r(post["depeg_pct"].median()),
           "post_volume_weighted_mean_pct": r(np.average(post["depeg_pct"], weights=post["volume_usd"])),
           "change_post_minus_pre_pp": r(post["depeg_pct"].mean() - pre["depeg_pct"].mean()),
           "weekend_hours": len(wk), "weekend_mean_pct": r(wk["depeg_pct"].mean()),
           "weekend_median_price": r(wk["price"].median(), 6),
           "weekend_share_hours_below_0.99": r((wk["price"] < 0.99).mean()),
           "after_backstop_mean_pct": r(after["depeg_pct"].mean()),
           "post_low_price": r(lo["price"], 6), "post_low_hour": int(lo["hours_from_event"]),
           "post_low_trades": int(lo["trade_count"]), "post_low_volume_usd": r(lo["volume_usd"], 0),
           "post_high_price": r(hi["price"], 6), "post_high_hour": int(hi["hours_from_event"]),
           "post_median_trades_per_hour": r(post["trade_count"].median(), 1),
           "post_median_volume_usd": r(post["volume_usd"].median(), 0)}
    if t not in ("DAI",):
        j = post.set_index("hours_from_event")["depeg_pct"].to_frame("x").join(dai.rename("dai"), how="inner")
        rec["post_hours_joint_with_dai"] = len(j)
        rec["post_corr_with_dai_depeg"] = r(j["x"].corr(j["dai"]))
    if t == "TUSD":
        # TUSD's single-hour extremes, and its mean once they are set aside.
        trimmed = post[(post["price"] > 0.95) & (post["price"] < 1.05)]
        rec["post_hours_outside_0.95_1.05"] = int(len(post) - len(trimmed))
        rec["post_mean_pct_excluding_those_hours"] = r(trimmed["depeg_pct"].mean())
    paths[t] = rec
R["control_paths"] = paths

# ---------- 2. Column D as USDC's change minus the pooled comparison change ----------
ctrl = pref[pref["treated"] == 0]
usdc = pref[pref["treated"] == 1]
dU = usdc[usdc["post"] == 1]["depeg_pct"].mean() - usdc[usdc["post"] == 0]["depeg_pct"].mean()
dC = ctrl[ctrl["post"] == 1]["depeg_pct"].mean() - ctrl[ctrl["post"] == 0]["depeg_pct"].mean()
R["col_d_decomposition"] = {
    "usdc_change_pp": r(dU), "pooled_comparison_change_pp": r(dC), "col_d_equals": r(dU - dC),
    "per_token_change_pp": {t: paths[t]["change_post_minus_pre_pp"] for t in sorted(ctrl["token"].unique())},
    "note": "OLS depeg ~ treated*post reproduces the difference of pooled means exactly; each comparison token "
            "enters with weight equal to its observed hours."}

# ---------- 3. Column D under alternative comparison pools ----------
pools = {
    "baseline_six_comparison_tokens": [],
    "drop_psm_linked_GUSD_USDP": PSM_LINKED,
    "drop_psm_linked_and_TUSD": PSM_LINKED + ["TUSD"],
    "no_code_path_to_USDC_or_DAI_USDT_TUSD": ["DAI", "FRAX"] + PSM_LINKED,
}
alt = {}
for name, drop in pools.items():
    d = pref[~pref["token"].isin(drop)].copy()
    rec = ols_cluster("depeg_pct ~ treated*post", d, "treated:post")
    rec.update(inference_block(d))
    alt[name] = rec
d = pref[pref["token"].isin(["USDC", "USDT"])]
alt["usdt_only_col_E"] = {"beta": r(smf.ols("depeg_pct ~ treated*post", data=d).fit().params["treated:post"]),
                          "N": len(d), "note": "one comparison token: no sampling-based SE (as in Table 6)"}
R["col_d_comparison_sets"] = alt

# ---------- 4. What the TUSD and USDP placebo estimates measure ----------
pr = {}
for t in ["TUSD", "USDP", "GUSD", "USDT"]:
    others = pref[pref["token"] != t]
    dO = others[others["post"] == 1]["depeg_pct"].mean() - others[others["post"] == 0]["depeg_pct"].mean()
    pr[t] = {"placebo_beta": r(placebo_beta(t, pref)), "own_change_pp": paths[t]["change_post_minus_pre_pp"],
             "others_pooled_change_incl_USDC_pp": r(dO), "own_post_mean_pct": paths[t]["post_mean_pct"]}
pr["note"] = ("A placebo estimate is the token's own change minus the pooled change of every other token, "
              "USDC included. A positive value means the token fell less than that pool, not that it rose.")
R["placebo_reading"] = pr

# ---------- 5. Equation (1), Table 5 ----------
def eq1(d, label_dep):
    out = {}
    for y in ["depeg_pct", "abs_depeg"]:
        out[y] = ols_cluster(f"{y} ~ {label_dep}*post", d, f"{label_dep}:post")
    return out


nu_f = pf[pf["treated"] == 0].copy()
nu = pn[pn["treated"] == 0].copy()
nu_nb = nu[nu["token"] != "BUSD"].copy()
nu_nb["psm_complete"] = nu_nb["token"].isin(["DAI", "FRAX"] + PSM_LINKED).astype(int)
e1 = {
    "of_record_frozen_window_incl_BUSD": eq1(nu_f, "usdc_dependent"),
    "committed_window_incl_BUSD": eq1(nu, "usdc_dependent"),
    "corrected_original_coding_DAI_FRAX": eq1(nu_nb, "usdc_dependent"),
    "corrected_psm_complete_coding_DAI_FRAX_GUSD_USDP": eq1(nu_nb, "psm_complete"),
    "corrected_drop_psm_linked": eq1(nu_nb[~nu_nb["token"].isin(PSM_LINKED)], "usdc_dependent"),
}
of = e1["of_record_frozen_window_incl_BUSD"]["depeg_pct"]
e1["of_record_replicates_table3_contagion_corrected_csv"] = bool(of["N"] == 862 and abs(of["beta"] + 5.503) < 0.001)


# The Section 6.2 sentence under Table 5 states the pooled post-minus-pre changes behind column 1's two coefficients
# (pooled over observations, the definition OLS uses, so dependent minus comparison equals each coefficient exactly).
def pooled_change(d, y):
    return d[d["post"] == 1][y].mean() - d[d["post"] == 0][y].mean()


_dep = nu_nb[nu_nb["token"].isin(["DAI", "FRAX"])]
_cmp = nu_nb[nu_nb["token"].isin(["USDT", "GUSD", "USDP", "TUSD"])]
e1["column1_group_changes"] = {
    "dependent_signed": r(pooled_change(_dep, "depeg_pct")), "comparison_signed": r(pooled_change(_cmp, "depeg_pct")),
    "dependent_abs": r(pooled_change(_dep, "abs_depeg")), "comparison_abs": r(pooled_change(_cmp, "abs_depeg"))}
R["equation1_code_dependency"] = e1

# ---------- 6. Column B's control-mean change ----------
busd_print = pn[(pn["token"] == "BUSD")].sort_values("depeg_pct", ascending=False).iloc[0]
cb = {}
for name, d in {"col_B_as_estimated": pn,
                "col_B_without_the_single_BUSD_print": pn.drop(index=busd_print.name),
                "col_B_without_BUSD": pn[pn["token"] != "BUSD"]}.items():
    c = d[d["treated"] == 0]
    rec = {"control_pre_mean_pct": r(c[c["post"] == 0]["depeg_pct"].mean()),
           "control_post_mean_pct": r(c[c["post"] == 1]["depeg_pct"].mean())}
    rec["control_change_pp"] = r(rec["control_post_mean_pct"] - rec["control_pre_mean_pct"])
    rec.update(ols_cluster("depeg_pct ~ treated*post", d, "treated:post"))
    cb[name] = rec
cb["busd_print"] = {"timestamp_utc": str(busd_print["timestamp"]), "hour": int(busd_print["hours_from_event"]),
                    "price": r(busd_print["price"], 6), "depeg_pct": r(busd_print["depeg_pct"], 1),
                    "trades": int(busd_print["trade_count"]), "volume_usd": r(busd_print["volume_usd"], 0),
                    "busd_post_median_pct": r(pn[(pn["token"] == "BUSD") & (pn["post"] == 1)]["depeg_pct"].median())}
R["col_b_decomposition"] = cb

# Table 6 column C (absolute depeg, same all-control sample as column B).
cc = {}
for name, d in {"col_C_as_estimated": pn, "col_C_without_the_single_BUSD_print": pn.drop(index=busd_print.name),
                "col_C_without_BUSD": pn[pn["token"] != "BUSD"]}.items():
    cc[name] = ols_cluster("abs_depeg ~ treated*post", d, "treated:post")
R["col_c_absolute"] = cc

# Every BUSD hour in the full 60-day panel more than 5 percent from par.
bf = pc[(pc["token"] == "BUSD") & (pc["depeg_pct"].abs() > 5)]
R["busd_full_panel_prints_over_5pct"] = [
    {"timestamp_utc": str(x["timestamp"]), "hour": int(x["hours_from_event"]), "price": r(x["price"], 6),
     "depeg_pct": r(x["depeg_pct"], 1), "trades": int(x["trade_count"])} for _, x in bf.iterrows()]

# ---------- Cross-sectional placebos (Section 7.1), of-record anchors, with and without BUSD ----------
# The R run's local-time anchors land 5 hours later in UTC on the committed panel (README panel-of-record note).
def placebo_did(anchor, upper_exclusive=None):
    lo = anchor - pd.Timedelta(hours=72)
    hi = upper_exclusive if upper_exclusive is not None else anchor + pd.Timedelta(hours=72)
    w = pc[(pc["timestamp"] >= lo) & ((pc["timestamp"] < hi) if upper_exclusive is not None
                                      else (pc["timestamp"] <= hi))].dropna(subset=["depeg_pct"]).copy()
    w["pp"] = (w["timestamp"] >= anchor).astype(int)
    return {"incl_BUSD": ols_cluster("depeg_pct ~ treated*pp", w, "treated:pp"),
            "excl_BUSD": ols_cluster("depeg_pct ~ treated*pp", w[w["token"] != "BUSD"], "treated:pp")}


pl = {"feb17_of_record_anchor": placebo_did(pd.Timestamp("2023-02-18 02:00:00")),
      "silvergate_of_record_anchor": placebo_did(pd.Timestamp("2023-03-09 02:00:00"),
                                                 upper_exclusive=pd.Timestamp("2023-03-11 02:00:00"))}
pl["feb17_replicates_gate_summary"] = bool(abs(pl["feb17_of_record_anchor"]["incl_BUSD"]["beta"] + 2.477) < 0.001)
# v3.7: the frozen Silvergate window [Mar 9 02:00, Mar 11 02:00) starts after both March 8 announcements (SVB 21:06
# UTC, Silvergate 21:30 UTC; sources/svb_timeline_2023-03/) and ends five hours into USDC's own onset. The intended
# window, from the 21:00 UTC bin of those announcements to the onset, is reported beside it.
pl["silvergate_intended_window_announcement_bin_to_onset"] = placebo_did(
    pd.Timestamp("2023-03-08 21:00:00"), upper_exclusive=EVENT)
pl["silvergate_replicates_gate_summary"] = bool(
    abs(pl["silvergate_of_record_anchor"]["incl_BUSD"]["beta"] + 0.053) < 0.001)
R["cross_sectional_placebos"] = pl

# ---------- 7. Dose response, Table A6 ----------
# DAI's USDC exposure (v3.7): the archive-node producer dai_psm_svb_state.py measures it as PSM USDC over all DAI
# issued (Vat.debt) at the last block before the hour of SVB's March 8, 2023 announcement. The panel's
# usdc_exposure_pct column
# keeps the superseded 0.329 for byte-stability (data/variable_definitions.md row 11), so the of-record replication,
# which the frozen R run estimated with 0.329, reads the column, and every committed-window estimate uses the
# measured value. The v3.6 figures at 0.329 are kept beside them so the movement is measured, not asserted.
DAI_EXPOSURE = json.load(open(Path(__file__).resolve().parent / "dai_psm_svb_state.json"))["dai_usdc_exposure"]
# FRAX's USDC exposure (2026-11-02; author decision handoff/decisions/a5-v37-frax-exposure-which-value-table-a6-prints.md,
# option RULE-SHARE). frax_usdc_exposure_svb.py reads FRAX at the same block as DAI and finds that a USDC share on DAI's
# basis cannot be read there, so every committed-window estimate uses FRAX's collateral ratio at that block
# (global_collateral_ratio()): the share of a FRAX mint or redemption settled in collateral, which its mint-and-redeem
# pool held as USDC. It is the conversion rule, not a balance-sheet share. The panel column keeps the printed 0.90 for
# byte-stability (data/variable_definitions.md row 11); the v3.7 estimates at 0.90 are kept beside the new ones, and
# FRAX dropped, FRAX at the producer's upper bound (every record counted as USDC) and FRAX at the USDC readable on
# Ethereum are reported as sensitivities.
FRAX_SHARES = json.load(open(Path(__file__).resolve().parent / "frax_usdc_exposure_svb.json"))["shares_of_supply_at_pin"]
FRAX_EXPOSURE = FRAX_SHARES["collateral_ratio"]


def with_dai_exposure(d, v=DAI_EXPOSURE):
    d = d.copy()
    d.loc[d["token"] == "DAI", "usdc_exposure_pct"] = v
    return d


def with_measured_exposure(d, frax=FRAX_EXPOSURE):
    """DAI at its measured share and FRAX at the decided value: every committed-window estimate since 2026-11-02."""
    d = with_dai_exposure(d)
    d.loc[d["token"] == "FRAX", "usdc_exposure_pct"] = frax
    return d


def without_psm_linked(d):
    return d[~d["token"].isin(PSM_LINKED)]


def without_frax(d):
    return d[d["token"] != "FRAX"]


def dose(d):
    return {y: ols_cluster(f"{y} ~ usdc_exposure_pct*post", d, "usdc_exposure_pct:post")
            for y in ["depeg_pct", "abs_depeg"]}


dr = {"dai_usdc_exposure": DAI_EXPOSURE,
      "frax_usdc_exposure": FRAX_EXPOSURE,
      "frax_usdc_exposure_basis": ("collateral ratio at block 16786062 (frax_usdc_exposure_svb.json "
                                   "shares_of_supply_at_pin.collateral_ratio); a conversion rule, not a balance-sheet "
                                   "share; author decision RULE-SHARE, 2026-11-02"),
      "of_record_frozen_window_incl_BUSD": dose(pf),
      "committed_window_incl_BUSD": dose(with_measured_exposure(pn)),
      "committed_window_excl_BUSD": dose(with_measured_exposure(pref)),
      "committed_window_excl_BUSD_and_psm_linked": dose(with_measured_exposure(without_psm_linked(pref))),
      "v3_7_frax_090_committed_window_incl_BUSD": dose(with_dai_exposure(pn)),
      "v3_7_frax_090_committed_window_excl_BUSD": dose(with_dai_exposure(pref)),
      "v3_7_frax_090_committed_window_excl_BUSD_and_psm_linked": dose(with_dai_exposure(without_psm_linked(pref))),
      "sensitivity_frax_dropped_committed_window_excl_BUSD": dose(with_dai_exposure(without_frax(pref))),
      "sensitivity_frax_dropped_committed_window_excl_BUSD_and_psm_linked":
          dose(with_dai_exposure(without_frax(without_psm_linked(pref)))),
      "sensitivity_frax_upper_bound_committed_window_excl_BUSD":
          dose(with_measured_exposure(pref, FRAX_SHARES["upper_bound_if_every_record_is_usdc"])),
      "sensitivity_frax_readable_lower_bound_committed_window_excl_BUSD":
          dose(with_measured_exposure(pref, FRAX_SHARES["usdc_readable_on_ethereum"])),
      "v3_6_dai_0329_committed_window_excl_BUSD": dose(pref),
      "v3_6_dai_0329_committed_window_excl_BUSD_and_psm_linked": dose(pref[~pref["token"].isin(PSM_LINKED)])}
o = dr["of_record_frozen_window_incl_BUSD"]["depeg_pct"]
dr["of_record_replicates_table4_dose_corrected_csv"] = bool(o["N"] == 1007 and abs(o["beta"] + 6.087) < 0.001)
R["dose_response"] = dr

# ---------- 8. Narrow CLII column, Table A7 column 2 ----------
cf = pf.dropna(subset=["clii"])
cl = {"of_record_frozen_window_four_verified_tokens": ols_cluster("depeg_pct ~ clii*post", cf, "clii:post"),
      "frozen_window_excl_BUSD": ols_cluster("depeg_pct ~ clii*post", cf[cf["token"] != "BUSD"], "clii:post"),
      "frozen_window_without_the_single_BUSD_print": ols_cluster(
          "depeg_pct ~ clii*post", cf[~((cf["token"] == "BUSD") & (cf["depeg_pct"] > 1000))], "clii:post")}
o = cl["of_record_frozen_window_four_verified_tokens"]
cl["of_record_replicates_table_clii_corrected_csv"] = bool(o["N"] == 573 and abs(o["beta"] - 10.952) < 0.001)
R["clii_narrow"] = cl


# Full-panel two-way fixed effects (token and hour), the Table 6 column A and Table A7 column 1 specification.
# Estimated by within-transformation (Frisch-Waugh-Lovell, alternating demeaning to 1e-12) rather than ~1,440
# hour dummies: the coefficient and residuals are identical, and the token-clustered variance applies the same
# small-sample factor statsmodels uses with the dummies, G/(G-1) * (N-1)/(N-K) with K = tokens + hours. The
# reproduction flags below check the archived values (clii_hac_extensions.py -4.8869 / 1.9002; Table 6 -1.4634).
def twfe(d, xcol, ycol="depeg_pct", gcol=None):
    # gcol (v3.8): cluster the variance on another column (the issuer, section 20) while keeping token and hour fixed
    # effects. Left at None, the clusters are the tokens and every line below computes exactly as before.
    d = d.dropna(subset=[ycol, xcol])
    y, x = d[ycol].to_numpy(float), d[xcol].to_numpy(float)
    ti = d["token"].astype("category").cat.codes.to_numpy()
    hi = d["timestamp"].astype("category").cat.codes.to_numpy()
    T, H = int(ti.max()) + 1, int(hi.max()) + 1

    def demean(v):
        v = v.copy()
        for _ in range(10000):
            old = v.copy()
            v -= (np.bincount(ti, v, T) / np.bincount(ti, minlength=T))[ti]
            v -= (np.bincount(hi, v, H) / np.bincount(hi, minlength=H))[hi]
            if np.max(np.abs(v - old)) < 1e-12:
                break
        return v

    yt, xt = demean(y), demean(x)
    b = (xt @ yt) / (xt @ xt)
    e = yt - b * xt
    N, K, G = len(y), T + H, T
    gi = ti
    if gcol is not None:
        gi = d[gcol].astype("category").cat.codes.to_numpy()
        G = int(gi.max()) + 1
    meat = sum((xt[gi == g] @ e[gi == g]) ** 2 for g in range(G))
    se = np.sqrt(G / (G - 1) * (N - 1) / (N - K) * meat / (xt @ xt) ** 2)
    out = {"beta": r(b, 6), "se": r(se, 6), "p_clusterT_df_Gminus1": r(2 * stats.t.sf(abs(b / se), df=G - 1), 6),
           "N": int(N), "G": int(G), "r2_within": r(1 - (e @ e) / (yt @ yt))}
    if gcol is not None:
        out["cluster"] = gcol
    return out


cfull = pc.dropna(subset=["clii"]).copy()
cfull["clii_post"] = cfull["clii"] * cfull["post"]
no_print_c = ~((cfull["token"] == "BUSD") & (cfull["depeg_pct"] > 1000))
R["clii_full_panel"] = {"as_frozen_four_verified_tokens": twfe(cfull, "clii_post"),
                        "without_the_single_BUSD_print": twfe(cfull[no_print_c], "clii_post")}
R["clii_full_panel"]["reproduces_clii_hac_results"] = bool(
    abs(R["clii_full_panel"]["as_frozen_four_verified_tokens"]["beta"] + 4.8869) < 1e-4 and
    abs(R["clii_full_panel"]["as_frozen_four_verified_tokens"]["se"] - 1.9002) < 1e-4)
# The eight-token extension with the manuscript's Table 1 scores (clii_hac_extensions.py TABLE1), same two variants.
TABLE1 = {"USDC": 0.92, "USDT": 0.52, "BUSD": 0.88, "DAI": 0.15, "FRAX": 0.08, "GUSD": 0.82, "USDP": 0.85, "TUSD": 0.55}
c8 = pc.copy()
c8["clii_post"] = c8["token"].map(TABLE1) * c8["post"]
no_print_8 = ~((c8["token"] == "BUSD") & (c8["depeg_pct"] > 1000))
R["clii_full_panel"]["eight_tokens_table1_scores"] = twfe(c8, "clii_post")
R["clii_full_panel"]["eight_tokens_without_the_single_BUSD_print"] = twfe(c8[no_print_8], "clii_post")
R["clii_full_panel"]["reproduces_eight_token_value"] = bool(
    abs(R["clii_full_panel"]["eight_tokens_table1_scores"]["beta"] + 1.9367) < 1e-4)
afull = pc.copy()
afull["did_tp"] = afull["treated"] * afull["post"]
no_print_a = ~((afull["token"] == "BUSD") & (afull["depeg_pct"] > 1000))
R["col_a_full_twfe"] = {"as_estimated": twfe(afull, "did_tp"),
                        "without_the_single_BUSD_print": twfe(afull[no_print_a], "did_tp"),
                        "without_BUSD": twfe(afull[afull["token"] != "BUSD"], "did_tp")}
R["col_a_full_twfe"]["reproduces_table6_col_a"] = bool(
    abs(R["col_a_full_twfe"]["as_estimated"]["beta"] + 1.4634) < 1e-4)

# BUSD's level: daily medians stay at par, so its exclusion rests on the wind-down and the prints, not a discount.
bd = pc[pc["token"] == "BUSD"].copy()
bd["day"] = bd["timestamp"].dt.date
dm = bd.groupby("day")["price"].median()
R["busd_level"] = {"daily_median_price_min": r(dm.min(), 6), "daily_median_price_max": r(dm.max(), 6),
                   "median_price_all_hours": r(bd["price"].median(), 6),
                   "weekend_median_price": paths["BUSD"]["weekend_median_price"],
                   "share_hours_below_0.99": r((bd["price"] < 0.99).mean()),
                   "share_hours_above_1.01": r((bd["price"] > 1.01).mean()), "hours": int(len(bd))}

# ---------- 9. Synthetic control without the PSM-linked donors ----------
def sc_fit(treated_col, donor_cols, pre, full):
    Y0, y1 = pre[donor_cols].values, pre[treated_col].values
    n = len(donor_cols)
    res = optimize.minimize(lambda w: np.mean((y1 - Y0 @ w) ** 2), np.ones(n) / n, bounds=[(0, 1)] * n,
                            constraints=[{"type": "eq", "fun": lambda w: w.sum() - 1}], method="SLSQP")
    w = res.x
    gap = full[treated_col].values - full[donor_cols].values @ w
    pre_m, post_m = full.index < 0, full.index >= 0
    rp, rq = np.sqrt(np.mean(gap[pre_m] ** 2)), np.sqrt(np.mean(gap[post_m] ** 2))
    return w, rp, rq, (rq / rp if rp > 0 else np.nan)


donors = ["USDT", "TUSD"]
wide = pn[pn["token"].isin(["USDC"] + donors)].pivot_table(index="hours_from_event", columns="token",
                                                            values="depeg_pct").dropna()
pre_w = wide[wide.index < 0]
w, rp, rq, ratio = sc_fit("USDC", donors, pre_w, wide)
ratios = {"USDC": ratio}
# With two donors a donor-as-treated placebo has a one-token pool, so its counterfactual is the other donor.
for dn in donors:
    other = [x for x in donors if x != dn][0]
    g = wide[dn].values - wide[other].values
    rp_d = np.sqrt(np.mean(g[wide.index < 0] ** 2)); rq_d = np.sqrt(np.mean(g[wide.index >= 0] ** 2))
    ratios[dn] = rq_d / rp_d if rp_d > 0 else np.nan
R["synthetic_control_ex_psm"] = {
    "donors": donors, "weights": {donors[i]: r(w[i]) for i in range(len(donors))},
    "joint_pre_hours": int((wide.index < 0).sum()), "joint_post_hours": int((wide.index >= 0).sum()),
    "rmspe_pre": r(rp), "rmspe_post": r(rq), "post_pre_ratio_usdc": r(ratio, 2),
    "placebo_ratios": {k: r(v, 2) for k, v in ratios.items()},
    "usdc_rank": sorted(ratios, key=lambda k: -ratios[k]).index("USDC") + 1, "n_units": len(ratios),
    "permutation_floor": r(1 / len(ratios)),
    "note": "Donor-as-treated placebos use the single remaining donor as their counterfactual."}

# ---------- 10. TUSD around the backstop ----------
tu = pn[pn["token"] == "TUSD"].set_index("hours_from_event")["price"]
R["tusd_backstop"] = {
    "mean_price_hours_43_to_48": r(tu[(tu.index >= 43) & (tu.index <= 48)].mean(), 4),
    "mean_price_hours_49_to_54": r(tu[(tu.index >= 49) & (tu.index <= 54)].mean(), 4),
    "mean_price_hours_55_to_72": r(tu[(tu.index >= 55) & (tu.index <= 72)].mean(), 4),
    "mean_price_hours_8_to_13": r(tu[(tu.index >= 8) & (tu.index <= 13)].mean(), 4)}

# ---------- 11. One artifact rule for every token (added after the in-session adversarial read) ----------
# The panel's only price screen is USDC-specific (price < 0.80). Other tokens keep impossible hourly VWAPs: 31 DAI
# hours between February 15 and March 5 print between $0.0008 and $0.78 on 23 to 198 trades, and USDP, TUSD,
# and BUSD carry further prints (BUSD's $12.56 at hour +28 is the only one inside the +/-72h window). Rule: drop
# any hourly VWAP more than 20 percent from par, the symmetric form of the USDC rule. Every SVB-window move in
# the panel stays inside it (the deepest hourly trough is FRAX at $0.900). Reported as a sensitivity beside
# each frozen value; it changes no preferred-sample estimate, which the asserts below check.
ART = 20.0


def art(d):
    return d[d["depeg_pct"].abs() <= ART]


arts = pc[pc["depeg_pct"].abs() > ART]
in_win = pn[pn["depeg_pct"].abs() > ART]
dai_art = arts[arts["token"] == "DAI"]
AR = {"rule": "drop hourly VWAPs more than 20 percent from par (price < 0.80 or > 1.20), every token",
      "rows_removed_full_panel_by_token": {t: int(n) for t, n in arts.groupby("token").size().items()},
      "rows_removed_in_72h_window": [{"token": x["token"], "hour": int(x["hours_from_event"]),
                                      "price": r(x["price"], 4)} for _, x in in_win.iterrows()],
      "dai_artifact_span": [str(dai_art["timestamp"].min()), str(dai_art["timestamp"].max())],
      "dai_artifact_price_range": [r(dai_art["price"].min(), 6), r(dai_art["price"].max(), 4)],
      "dai_artifact_trades_range": [int(dai_art["trade_count"].min()), int(dai_art["trade_count"].max())]}
# The preferred sample has no artifact row, so column D, Table 5, and Table A6 are unchanged by the rule.
AR["col_d_unchanged"] = bool(len(pref) == len(art(pref)))
AR["col_b_with_rule"] = ols_cluster("depeg_pct ~ treated*post", art(pn), "treated:post")
AR["col_c_with_rule"] = ols_cluster("abs_depeg ~ treated*post", art(pn), "treated:post")
AR["col_a_with_rule"] = twfe(art(afull), "did_tp")
AR["clii_full_4_with_rule"] = twfe(art(cfull), "clii_post")
AR["clii_full_8_with_rule"] = twfe(art(c8), "clii_post")
c7 = c8[c8["token"] != "BUSD"]
AR["clii_full_7_exBUSD_as_frozen"] = twfe(c7, "clii_post")
AR["clii_full_7_exBUSD_with_rule"] = twfe(art(c7), "clii_post")
AR["clii_narrow_4_with_rule"] = ols_cluster("depeg_pct ~ clii*post", art(cf), "clii:post")
# USDC's own mean move on clii_full_4_with_rule's sample (full panel, post period to the panel's last hour), so that
# coefficient can be read beside a USDC move on the SAME window (Section 7.3). col_d_decomposition's usdc_change_pp is
# the +/-72h window and is not comparable with a full-panel coefficient.
u4 = art(cfull)
u4 = u4[u4["token"] == "USDC"]
u4_pre, u4_post = u4[u4["post"] == 0], u4[u4["post"] == 1]
AR["clii_full_4_usdc_own_move"] = {
    "pre_hours": len(u4_pre), "post_hours": len(u4_post), "last_post_hour_utc": str(u4_post["timestamp"].max()),
    "pre_mean_pct": r(u4_pre["depeg_pct"].mean()), "post_mean_pct": r(u4_post["depeg_pct"].mean()),
    "change_post_minus_pre_pp": r(u4_post["depeg_pct"].mean() - u4_pre["depeg_pct"].mean())}


def placebo_did_rule(anchor, upper_exclusive=None):
    lo = anchor - pd.Timedelta(hours=72)
    hi = upper_exclusive if upper_exclusive is not None else anchor + pd.Timedelta(hours=72)
    w = pc[(pc["timestamp"] >= lo) & ((pc["timestamp"] < hi) if upper_exclusive is not None
                                      else (pc["timestamp"] <= hi))].dropna(subset=["depeg_pct"]).copy()
    w["pp"] = (w["timestamp"] >= anchor).astype(int)
    w = art(w)
    rm = pc[(pc["timestamp"] >= lo) & (pc["timestamp"] <= hi) & (pc["depeg_pct"].abs() > ART)]
    return {"rows_removed": int(len(rm)), "removed_tokens": sorted(rm["token"].unique()),
            "removed_price_range": [r(rm["price"].min(), 6), r(rm["price"].max(), 6)] if len(rm) else None,
            "removed_all_before_anchor": bool((rm["timestamp"] < anchor).all()) if len(rm) else None,
            "incl_BUSD": ols_cluster("depeg_pct ~ treated*pp", w, "treated:pp"),
            "excl_BUSD": ols_cluster("depeg_pct ~ treated*pp", w[w["token"] != "BUSD"], "treated:pp")}


AR["feb17_placebo_with_rule"] = placebo_did_rule(pd.Timestamp("2023-02-18 02:00:00"))
AR["silvergate_placebo_with_rule"] = placebo_did_rule(pd.Timestamp("2023-03-09 02:00:00"),
                                                      upper_exclusive=pd.Timestamp("2023-03-11 02:00:00"))
# Table 2's dependent-group pre-event mean (full window, MIM and LUSD dropped, before any clip), with the rule.
full = panel[~panel["token"].isin(["MIM", "LUSD"])].dropna(subset=["depeg_pct"])
dep_pre = full[(full["token"].isin(["DAI", "FRAX"])) & (full["post"] == 0)]
lo_c, hi_c = np.percentile(full["depeg_pct"], [1, 99])
AR["table2_dependent_pre_mean"] = {
    "clipped_as_printed": r(dep_pre["depeg_pct"].clip(lo_c, hi_c).mean(), 4),
    "with_rule_unclipped": r(art(dep_pre)["depeg_pct"].mean(), 4),
    "with_rule_clipped": r(art(dep_pre)["depeg_pct"].clip(lo_c, hi_c).mean(), 4),
    "dai_hours_at_or_below_clip_floor": int((dep_pre[dep_pre["token"] == "DAI"]["depeg_pct"] <= lo_c).sum())}
# DAI also prints between $0.80 and $0.98 on 38 pre-event hours (February 25 to March 3, and $0.855 on March 7
# at hour -91), which no price screen separates cleanly from genuine moves. A stricter screen bounds what
# they still do: the 20 percent rule everywhere plus a 5 percent rule outside the +/-72h window, where no
# genuine SVB-episode move lies. Inside the window it drops nothing the 20 percent rule keeps.
inwin_pc = (pc["hours_from_event"] >= -72) & (pc["hours_from_event"] <= 72)


def strict(d):
    w = (d["hours_from_event"] >= -72) & (d["hours_from_event"] <= 72)
    return d[(d["depeg_pct"].abs() <= ART) & (w | (d["depeg_pct"].abs() <= 5.0))]


AR["strict_screen"] = {
    "rule": "20 percent everywhere plus 5 percent outside the +/-72h window",
    "rows_removed_full_panel_by_token": {t: int(n) for t, n in
                                         pc[~pc.index.isin(strict(pc).index)].groupby("token").size().items()},
    "col_a": twfe(strict(afull), "did_tp"),
    "clii_full_4": twfe(strict(cfull), "clii_post"),
    "clii_full_8": twfe(strict(c8), "clii_post"),
    "clii_full_7_exBUSD": twfe(strict(c7), "clii_post"),
    "dependent_pre_mean_unclipped": r(strict(dep_pre)["depeg_pct"].mean(), 4)}
AR["pre_event_medians_full_window"] = {t: r(full[(full["token"] == t) & (full["post"] == 0)]["depeg_pct"].median(), 4)
                                       for t in ["DAI", "FRAX", "USDC", "USDT"]}
dai_mid = full[(full["token"] == "DAI") & (full["post"] == 0) & (full["price"] >= 0.80) & (full["price"] < 0.98)]
AR["dai_pre_event_hours_080_to_098"] = {"hours": int(len(dai_mid)), "first": str(dai_mid["timestamp"].min()),
                                        "last": str(dai_mid["timestamp"].max())}
R["artifact_rule"] = AR

# ---------- 12. TUSD without its two isolated prints, weekend-window correlations, and FE versions ----------
post_all = pn[pn["post"] == 1]
tu_post = post_all[post_all["token"] == "TUSD"].set_index("hours_from_event")["depeg_pct"]
tu_iso = tu_post[(tu_post.index.isin([paths["TUSD"]["post_low_hour"], paths["TUSD"]["post_high_hour"]]))]
dai_post = post_all[post_all["token"] == "DAI"].set_index("hours_from_event")["depeg_pct"]
tu_clean = tu_post.drop(index=tu_iso.index)
wk_mask = lambda s: s[(s.index >= DISCLOSURE_BIN) & (s.index < BACKSTOP_BIN)]
tp = pn[pn["token"] == "TUSD"].set_index("hours_from_event")["price"]
R["tusd_detail"] = {
    "isolated_print_hours": [int(h) for h in tu_iso.index],
    "corr_with_dai_post_without_isolated_prints": r(tu_clean.to_frame("x").join(dai_post.rename("d"), how="inner").corr().iloc[0, 1]),
    "corr_with_dai_weekend_without_isolated_prints": r(wk_mask(tu_clean).to_frame("x").join(dai_post.rename("d"), how="inner").corr().iloc[0, 1]),
    "price_hours_10_11_12": [r(tp.get(h, np.nan), 4) for h in (10, 11, 12)],
    "weekend_low_without_isolated_prints": r(1 + wk_mask(tu_clean).min() / 100, 4)}
wkc = {}
for t in ["GUSD", "USDP", "USDT", "TUSD"]:
    s = post_all[post_all["token"] == t].set_index("hours_from_event")["depeg_pct"]
    j = wk_mask(s).to_frame("x").join(dai_post.rename("d"), how="inner")
    wkc[t] = {"weekend_corr_with_dai": r(j.corr().iloc[0, 1]), "hours": len(j)}
R["weekend_window_correlations"] = wkc
# Equation (1) as written carries token and hour fixed effects; the tables report the pooled contrast, as frozen.
ef = nu_nb.copy()
ef["dep_post"] = ef["usdc_dependent"] * ef["post"]
ef["psm_post"] = ef["psm_complete"] * ef["post"]
R["equation1_with_token_and_hour_fe"] = {"two_token_coding": twfe(ef, "dep_post"), "psm_complete_coding": twfe(ef, "psm_post")}
pe = with_measured_exposure(pref)
pe["exp_post"] = pe["usdc_exposure_pct"] * pe["post"]
R["equation4_with_token_and_hour_fe"] = twfe(pe, "exp_post")
pe7 = with_dai_exposure(pref)
pe7["exp_post"] = pe7["usdc_exposure_pct"] * pe7["post"]
R["equation4_with_token_and_hour_fe_v3_7_frax_090"] = twfe(pe7, "exp_post")
pe_nf = with_dai_exposure(without_frax(pref))
pe_nf["exp_post"] = pe_nf["usdc_exposure_pct"] * pe_nf["post"]
R["equation4_with_token_and_hour_fe_sensitivity_frax_dropped"] = twfe(pe_nf, "exp_post")
pe0 = pref.copy()
pe0["exp_post"] = pe0["usdc_exposure_pct"] * pe0["post"]
R["equation4_with_token_and_hour_fe_v3_6_dai_0329"] = twfe(pe0, "exp_post")

# ---------- 13. Fixed-effects counterparts of every pooled narrow-window estimate (v3.7) ----------
# Tables 5, 6 (columns B to E), A6 and A7 (columns 3 and 4) report the pooled group-by-period contrast, as the frozen
# run did. The panel is unbalanced, so the pooled contrast and the token-and-hour fixed-effects estimate of the
# displayed equations differ; the manuscript prints both. Same samples as the pooled estimates above.
ef_abs = {"two_token_coding": twfe(ef, "dep_post", "abs_depeg"), "psm_complete_coding": twfe(ef, "psm_post", "abs_depeg")}
t6 = {}
for name, d in {"B_all_comparison_tokens": pn, "D_drop_BUSD": pref,
                "E_usdc_vs_usdt": pn[pn["token"].isin(["USDC", "USDT"])]}.items():
    d = d.copy()
    d["did_tp"] = d["treated"] * d["post"]
    t6[name] = twfe(d, "did_tp")
    if name == "B_all_comparison_tokens":
        t6["C_absolute_depeg"] = twfe(d, "did_tp", "abs_depeg")
cfe = cf.copy()
cfe["clii_post"] = cfe["clii"] * cfe["post"]
R["fixed_effects_counterparts"] = {
    "table5": {"col1_depeg_two_token": R["equation1_with_token_and_hour_fe"]["two_token_coding"],
               "col2_absdepeg_two_token": ef_abs["two_token_coding"],
               "col3_depeg_psm_complete": R["equation1_with_token_and_hour_fe"]["psm_complete_coding"],
               "col4_absdepeg_psm_complete": ef_abs["psm_complete_coding"]},
    "table6": t6,
    "tableA6": {"col1_depeg": R["equation4_with_token_and_hour_fe"], "col2_absdepeg": twfe(pe, "exp_post", "abs_depeg")},
    "tableA6_v3_7_frax_090": {"col1_depeg": R["equation4_with_token_and_hour_fe_v3_7_frax_090"],
                              "col2_absdepeg": twfe(pe7, "exp_post", "abs_depeg")},
    "tableA7": {"col3_narrow": twfe(cfe, "clii_post"), "col4_narrow_artifact_screen": twfe(art(cfe), "clii_post")},
}

# ---------- 14. CLII extension with published issuer scores only (v3.7) ----------
# v3.6 extended the CLII regression to eight tokens with Table 1's values, two of which (TUSD 0.55, FRAX 0.08) have
# no published score and one of which (USDP 0.85) is not Paxos's published 0.88. v3.7 extends only to tokens whose
# issuer has a published score: Circle 0.92, Paxos 0.88 (BUSD and USDP) and Gemini 0.82 (Zukowski 2026a, the CLII
# paper), and Tether 0.52 and MakerDAO 0.15 (the recalibration in Zukowski 2026b). TABLE1 above stays as the v3.6
# record so its printed values remain reproducible.
PUBLISHED = {"USDC": 0.92, "USDT": 0.52, "BUSD": 0.88, "DAI": 0.15, "GUSD": 0.82, "USDP": 0.88}
c6 = pc[pc["token"].isin(PUBLISHED)].copy()
c6["clii_post"] = c6["token"].map(PUBLISHED) * c6["post"]
c5 = c6[c6["token"] != "BUSD"].copy()
R["clii_published_scores_extension"] = {
    "scores": PUBLISHED,
    "six_tokens_unscreened": twfe(c6, "clii_post"), "six_tokens_artifact_screen": twfe(art(c6), "clii_post"),
    "six_tokens_strict_screen": twfe(strict(c6), "clii_post"),
    "five_tokens_excl_BUSD_unscreened": twfe(c5, "clii_post"),
    "five_tokens_excl_BUSD_artifact_screen": twfe(art(c5), "clii_post"),
    "five_tokens_excl_BUSD_strict_screen": twfe(strict(c5), "clii_post"),
}
# The v3.6 eight-token set with only the USDP value corrected (TUSD 0.55 and FRAX 0.08 kept, unpublished), to show
# what the two unpublished values do to the published-score result.
c8p = c8.copy()
c8p["clii_post"] = c8p["token"].map({**TABLE1, "USDP": 0.88}) * c8p["post"]
R["clii_published_scores_extension"]["eight_tokens_usdp_088_with_unpublished_frax_tusd"] = {
    "unscreened": twfe(c8p, "clii_post"), "artifact_screen": twfe(art(c8p), "clii_post")}

# ---------- 15. The PSM's debt ceiling over the weekend and the DAI-minus-USDC price gap (v3.7) ----------
# dai_psm_svb_state.json reads the PSM at the last block before each UTC hour, so the row bounded at hour start
# 21:00 + (k + 1) gives the state at the END of event-hour bin k. A bin is capped when the PSM's debt is within one
# million DAI of its ceiling at the end of the bin. Gap = DAI's hourly DEX VWAP minus USDC's, in cents.
ps = json.load(open(Path(__file__).resolve().parent / "dai_psm_svb_state.json"))
capped, raises = {}, []
for row in ps["hourly"]:
    k = int((pd.Timestamp(row["bound_exclusive_utc"].replace("Z", "")) - EVENT) / pd.Timedelta(hours=1)) - 1
    capped[k] = (row["psm_ilk_line_dai"] - row["psm_ilk_debt_dai"]) < 1e6
    li = row["autoline_last_increase_utc"]
    if not li.startswith("1970") and li not in raises:
        raises.append(li)
hp = pn[pn["token"].isin(["USDC", "DAI"])].pivot_table(index="hours_from_event", columns="token", values="price")
gap = ((hp["DAI"] - hp["USDC"]) * 100).dropna()
runs, cur = [], []
for k in sorted(capped):
    if capped[k] and (not cur or k == cur[-1] + 1):
        cur.append(k)
    elif capped[k]:
        runs.append(cur)
        cur = [k]
    elif cur:
        runs.append(cur)
        cur = []
if cur:
    runs.append(cur)
wk = gap[(gap.index >= DISCLOSURE_BIN) & (gap.index < BACKSTOP_BIN)]
in_cap = wk[[capped.get(k, False) for k in wk.index]]
open_ = wk[[not capped.get(k, False) for k in wk.index]]
R["psm_cap_windows"] = {
    "ceiling_raises_utc": raises,
    "capped_bin_runs": [[c[0], c[-1]] for c in runs],
    "weekend_window_bins": [DISCLOSURE_BIN, BACKSTOP_BIN - 1],
    "gap_cents_mean_capped_bins": r(in_cap.mean(), 2), "capped_bins_n": int(len(in_cap)),
    "gap_cents_mean_open_bins": r(open_.mean(), 2), "open_bins_n": int(len(open_)),
    "gap_cents_max": r(wk.max(), 2), "gap_cents_max_bin": int(wk.idxmax()),
    "gap_cents_by_capped_run": [{"bins": [c[0], c[-1]], "mean": r(gap[gap.index.isin(c)].mean(), 2),
                                 "max": r(gap[gap.index.isin(c)].max(), 2), "n": int(gap.index.isin(c).sum())}
                                for c in runs],
    "bins_gap_above_1_cent": [int(k) for k, v in gap.items() if v > 1.0],
    "gap_cents_by_bin": {int(k): r(v, 2) for k, v in gap[(gap.index >= 0) & (gap.index <= 60)].items()},
}

# ======================================================================================================================
# v3.8 additions (2026-12-17, handoff/dispatch/a5_v38_followthrough_rebuild_and_second_read_2026-12-17.md, Phase 1
# item 3). Six blocks the OpenAI-reads take-in found owed (research_content/papers/A5_svb_causal/
# OPENAI_READS_TAKE_IN_2026-12-17.md; the investigators' scratch measurements are under handoff/evidence/
# openai_reads_take_in_2026-12-17/A5_svb_causal/investigators/inv3 and inv4). Every block below only ADDS keys after
# psm_cap_windows: no earlier key or value changes (handoff/evidence/a5_v38_followthrough_2026-12-17/receipts/).
# ======================================================================================================================

# ---------- 16. Correlations with DAI on one hour set (reader row S2:005:32) ----------
# control_paths gives each token's post-event correlation with DAI over the hours that token shares with DAI, so the
# hour sets differ by token, and tusd_detail sets aside TUSD's two isolated prints only. Here the same Pearson
# correlations: on each token's own hours (they equal control_paths), on ONE common set, the post-event hours at which
# DAI and all six other preferred-panel tokens trade, with and without TUSD's two prints, and under one rule applied
# to every token (each hour within 5 percent of par; a stress test, since it also removes the genuine crisis hours of
# the tokens that co-depegged with USDC). The artifact screen of section 11 removes no post-event hour of these tokens.
CORR_TOKENS = ["USDC", "FRAX", "GUSD", "USDP", "TUSD", "USDT"]
cp_post = post_all[post_all["token"].isin(CORR_TOKENS + ["DAI"])]
cp_wide = cp_post.pivot_table(index="hours_from_event", columns="token", values="depeg_pct")
tusd_print_hours = R["tusd_detail"]["isolated_print_hours"]


def corr_with_dai(wd, toks):
    out = {}
    for t in toks:
        j = wd[[t, "DAI"]].dropna()
        out[t] = {"corr": r(j[t].corr(j["DAI"])), "hours": int(len(j))}
    return out


cp_common = cp_wide[CORR_TOKENS + ["DAI"]].dropna()
cp_common_trim = cp_common[~cp_common.index.isin(tusd_print_hours)]
own = corr_with_dai(cp_wide, CORR_TOKENS)
cp_5 = cp_post[(cp_post["price"] > 0.95) & (cp_post["price"] < 1.05)].pivot_table(
    index="hours_from_event", columns="token", values="depeg_pct")
R["dai_correlations_common_hours"] = {
    "tokens": CORR_TOKENS,
    "own_hours_untrimmed": own,
    "own_hours_equal_control_paths": bool(all(
        own[t]["corr"] == paths[t]["post_corr_with_dai_depeg"] and own[t]["hours"] == paths[t]["post_hours_joint_with_dai"]
        for t in CORR_TOKENS)),
    "common_hours": int(len(cp_common)),
    "common_hours_list": [int(h) for h in cp_common.index],
    "common_hours_untrimmed": {t: r(cp_common[t].corr(cp_common["DAI"])) for t in CORR_TOKENS},
    "tusd_print_hours_set_aside": tusd_print_hours,
    "common_hours_tusd_prints_set_aside": int(len(cp_common_trim)),
    "common_hours_tusd_prints_set_aside_corr": {t: r(cp_common_trim[t].corr(cp_common_trim["DAI"])) for t in CORR_TOKENS},
    "own_hours_tusd_prints_set_aside": corr_with_dai(cp_wide[~cp_wide.index.isin(tusd_print_hours)], ["TUSD"])["TUSD"],
    "uniform_5pct_rule_own_hours": corr_with_dai(cp_5, CORR_TOKENS),
    "uniform_5pct_rule_note": ("every token's hour kept only when its price is within 5 percent of par (DAI's too); this "
                               "removes the crisis hours of USDC, DAI, FRAX and GUSD as well as TUSD's two prints, so it "
                               "is a stress test of the ordering, not a cleaning rule"),
    "artifact_screen_removes_post_hours_of_these_tokens": int((cp_post["depeg_pct"].abs() > ART).sum()),
}

# ---------- 17. Synthetic control without GUSD and USDP on the main fit's hours (reader row S2:005:43) ----------
# synthetic_control_ex_psm (section 9) re-derives its hours: every hour USDC, USDT and TUSD all trade (35 pre-event,
# 70 post-event), so its ratio's move from the main fit's 168.66 (master_analysis.py section 8) mixes the smaller donor
# pool with the longer fitting sample. Here the same two-donor fit on the main fit's own hours, the 6 pre-event and
# 58 post-event hours at which USDC and all four donors trade, which isolates the donor change; the main fit is
# re-estimated on those hours as a reproduction check, and both fits' hour masks are listed.
SC_DONORS4 = ["USDT", "GUSD", "USDP", "TUSD"]
sc_wide4 = pn[pn["token"].isin(["USDC"] + SC_DONORS4)].pivot_table(
    index="hours_from_event", columns="token", values="depeg_pct").dropna()
sc_pre4 = sc_wide4[sc_wide4.index < 0]
w4_, rp4_, rq4_, ratio4_ = sc_fit("USDC", SC_DONORS4, sc_pre4, sc_wide4)
w2_, rp2_, rq2_, ratio2_ = sc_fit("USDC", donors, sc_pre4, sc_wide4)
ratios2_ = {"USDC": ratio2_}
for dn in donors:
    other = [x for x in donors if x != dn][0]
    g = sc_wide4[dn].values - sc_wide4[other].values
    rp_d = np.sqrt(np.mean(g[sc_wide4.index < 0] ** 2)); rq_d = np.sqrt(np.mean(g[sc_wide4.index >= 0] ** 2))
    ratios2_[dn] = rq_d / rp_d if rp_d > 0 else np.nan
R["synthetic_control_ex_psm_identical_hours"] = {
    "donors": donors, "weights": {donors[i]: r(w2_[i]) for i in range(len(donors))},
    "joint_pre_hours": int((sc_wide4.index < 0).sum()), "joint_post_hours": int((sc_wide4.index >= 0).sum()),
    "rmspe_pre": r(rp2_), "rmspe_post": r(rq2_), "post_pre_ratio_usdc": r(ratio2_, 2),
    "placebo_ratios": {k: r(v, 2) for k, v in ratios2_.items()},
    "usdc_rank": sorted(ratios2_, key=lambda k: -ratios2_[k]).index("USDC") + 1, "n_units": len(ratios2_),
    "permutation_floor": r(1 / len(ratios2_)),
    "main_fit_on_these_hours": {
        "donors": SC_DONORS4, "weights": {SC_DONORS4[i]: r(w4_[i]) for i in range(len(SC_DONORS4))},
        "rmspe_pre": r(rp4_), "rmspe_post": r(rq4_), "post_pre_ratio_usdc": r(ratio4_, 2),
        "reproduces_master_analysis_168_66": bool(round(float(ratio4_), 2) == 168.66)},
    "ratio_path": {"main_fit_four_donors": r(ratio4_, 2), "two_donors_same_hours": r(ratio2_, 2),
                   "two_donors_own_hours_synthetic_control_ex_psm": R["synthetic_control_ex_psm"]["post_pre_ratio_usdc"]},
    "hour_masks": {
        "main_fit_and_this_fit_pre": [int(h) for h in sc_wide4.index[sc_wide4.index < 0]],
        "main_fit_and_this_fit_post": [int(h) for h in sc_wide4.index[sc_wide4.index >= 0]],
        "synthetic_control_ex_psm_pre": [int(h) for h in wide.index[wide.index < 0]],
        "synthetic_control_ex_psm_post": [int(h) for h in wide.index[wide.index >= 0]]},
    "note": "Donor-as-treated placebos use the single remaining donor as their counterfactual, as in section 9."}

# ---------- 18. Table A7 columns 3 and 4 over the committed window (reader rows S1 single pr-a5-p1of1-astra-13, S2:005:28) ----------
# clii_narrow (section 8) and fixed_effects_counterparts.tableA7 estimate the narrow CLII column over the frozen run's
# window placement (FROZEN_LO to FROZEN_HI, 573 rows); over the committed window the four scored tokens give 572. The
# same pooled and fixed-effects estimates over the committed window, with each window's rows by token and the rows the
# five-hour shift moves, so Tables 6 and A7 reconcile by token and timestamp. Column 3 here equals
# clii_hac_results.json clii_4token_narrow (+11.7134, SE 11.861, N 572; clii_hac_extensions.py), checked below.
cn = pn.dropna(subset=["clii"])
cne = cn.copy()
cne["clii_post"] = cne["clii"] * cne["post"]
no_print_cn = ~((cn["token"] == "BUSD") & (cn["depeg_pct"] > 1000))
cw = {"committed_window_four_verified_tokens": ols_cluster("depeg_pct ~ clii*post", cn, "clii:post"),
      "committed_window_artifact_screen": ols_cluster("depeg_pct ~ clii*post", art(cn), "clii:post"),
      "committed_window_without_the_single_BUSD_print": ols_cluster("depeg_pct ~ clii*post", cn[no_print_cn], "clii:post"),
      "committed_window_excl_BUSD": ols_cluster("depeg_pct ~ clii*post", cn[cn["token"] != "BUSD"], "clii:post"),
      "fe_committed_window_four_verified_tokens": twfe(cne, "clii_post"),
      "fe_committed_window_artifact_screen": twfe(art(cne), "clii_post"),
      "fe_committed_window_excl_BUSD": twfe(cne[cne["token"] != "BUSD"], "clii_post")}
_c3 = cw["committed_window_four_verified_tokens"]
cw["reproduces_clii_hac_results_clii_4token_narrow"] = bool(
    round(_c3["beta"], 4) == 11.7134 and round(_c3["se"], 3) == 11.861 and _c3["N"] == 572)
cw["artifact_screen_equals_without_the_single_BUSD_print"] = bool(
    cw["committed_window_artifact_screen"] == cw["committed_window_without_the_single_BUSD_print"])
_ck = set(zip(cn["token"], cn["timestamp"]))
_fk = set(zip(cf["token"], cf["timestamp"]))
cw["rows_by_token"] = {"committed_window": {t: int(n) for t, n in cn.groupby("token").size().items()},
                       "frozen_window": {t: int(n) for t, n in cf.groupby("token").size().items()}}
cw["rows_only_in_committed_window_by_token"] = {t: sum(1 for k in _ck - _fk if k[0] == t) for t in sorted(cn["token"].unique())}
cw["rows_only_in_frozen_window_by_token"] = {t: sum(1 for k in _fk - _ck if k[0] == t) for t in sorted(cf["token"].unique())}
R["clii_narrow_committed_window"] = cw

# ---------- 19. Table A6 influence (reader row S2:005:40) ----------
# The dose-response slope with each identifying group removed in turn, on Table A6 column 1's sample
# (dose_response.committed_window_excl_BUSD: committed window, BUSD excluded, DAI at its measured share and FRAX at
# its collateral ratio). DAI and FRAX are the only interior exposures; USDC sits at 1 and the other tokens at 0, so
# dropping both interior tokens leaves an endpoints-only contrast.
a6 = with_measured_exposure(pref)
infl = {"exposure_values": {t: r(v) for t, v in a6.groupby("token")["usdc_exposure_pct"].first().items()},
        "baseline_key": "dose_response.committed_window_excl_BUSD",
        "drop_USDC": dose(a6[a6["token"] != "USDC"]),
        "drop_DAI": dose(a6[a6["token"] != "DAI"]),
        "drop_FRAX": dose(a6[a6["token"] != "FRAX"]),
        "endpoints_only_drop_DAI_and_FRAX": dose(a6[~a6["token"].isin(["DAI", "FRAX"])])}
infl["drop_FRAX_equals_sensitivity_frax_dropped"] = bool(
    infl["drop_FRAX"] == dr["sensitivity_frax_dropped_committed_window_excl_BUSD"])
R["dose_response_influence"] = infl

# ---------- 20. The published-score CLII extension clustered by issuer (reader row S2:005:57) ----------
# clii_published_scores_extension (section 14) clusters by token, but BUSD and USDP both take Paxos's score, so the six
# tokens come from five issuers. The same full-panel two-way fixed-effects fits clustered by issuer (G = 5, t(G-1)
# p-values, the same small-sample factor with K = tokens + hours), and the other one-product-per-issuer fit, without
# USDP instead of BUSD (the fit without BUSD is clii_published_scores_extension.five_tokens_excl_BUSD_*).
ISSUER = {"USDC": "Circle", "USDT": "Tether", "BUSD": "Paxos", "USDP": "Paxos", "DAI": "MakerDAO", "GUSD": "Gemini"}
c6i = c6.copy()
c6i["issuer"] = c6i["token"].map(ISSUER)
c5u = c6i[c6i["token"] != "USDP"]
R["clii_published_scores_issuer_clusters"] = {
    "issuer_of_token": ISSUER, "tokens": len(ISSUER), "issuers": len(set(ISSUER.values())),
    "six_tokens_unscreened_issuer_clusters": twfe(c6i, "clii_post", gcol="issuer"),
    "six_tokens_artifact_screen_issuer_clusters": twfe(art(c6i), "clii_post", gcol="issuer"),
    "six_tokens_strict_screen_issuer_clusters": twfe(strict(c6i), "clii_post", gcol="issuer"),
    "token_cluster_values": "clii_published_scores_extension.six_tokens_*",
    "five_tokens_excl_USDP_unscreened": twfe(c5u, "clii_post"),
    "five_tokens_excl_USDP_artifact_screen": twfe(art(c5u), "clii_post"),
    "five_tokens_excl_USDP_strict_screen": twfe(strict(c5u), "clii_post"),
    "five_tokens_excl_BUSD_values": "clii_published_scores_extension.five_tokens_excl_BUSD_*"}

# ---------- 21. Table 6 columns B to E over the frozen run's window (reader row S2:005:83) ----------
# Data and code availability says every frozen narrow-window count and estimate reproduces when the committed panel is
# evaluated over the frozen run's window placement (FROZEN_LO to FROZEN_HI, the panel's own post indicator from
# 2023-03-10 21:00 UTC). Earlier sections carry that check for Tables 5, A6 and A7 and both placebos; this block carries
# it for Table 6 columns B to E, the USDC and comparison-token row splits, and the raw decomposition, each against the
# value printed in of_record_provenance/corrected_log.txt (lines 4 to 28), and lists the rows the five-hour shift moves.
LOG_T6 = {"B_all_comparison_tokens": (-4.0792, 2.4947, 0.1460, 1007), "C_absolute_depeg": (-0.5937, 1.9830, 0.7733, None),
          "D_drop_BUSD": (-1.6004, 0.6235, 0.0425, 869), "E_usdc_vs_usdt": (-3.6376, None, None, 290)}


def near(x, v):
    return x is not None and abs(x - v) < 5e-5  # half a unit in the log's fourth decimal


t6f = {"window_utc": [str(FROZEN_LO), str(FROZEN_HI)],
       "committed_window_utc": [str(EVENT - pd.Timedelta(hours=72)), str(EVENT + pd.Timedelta(hours=72))],
       "B_all_comparison_tokens": ols_cluster("depeg_pct ~ treated*post", pf, "treated:post"),
       "C_absolute_depeg": ols_cluster("abs_depeg ~ treated*post", pf, "treated:post"),
       "D_drop_BUSD": ols_cluster("depeg_pct ~ treated*post", pf[pf["token"] != "BUSD"], "treated:post")}
_e = pf[pf["token"].isin(["USDC", "USDT"])]
t6f["E_usdc_vs_usdt"] = {"beta": r(smf.ols("depeg_pct ~ treated*post", data=_e).fit().params["treated:post"]),
                         "N": int(len(_e)), "note": "one comparison token: no sampling-based SE (as in Table 6)"}
_u, _c = pf[pf["token"] == "USDC"], pf[pf["token"] != "USDC"]
t6f["usdc_pre_post_rows"] = [int((_u["post"] == 0).sum()), int((_u["post"] == 1).sum())]
t6f["comparison_pre_post_rows"] = [int((_c["post"] == 0).sum()), int((_c["post"] == 1).sum())]
t6f["raw_decomposition_pct"] = {
    "usdc_pre": r(_u[_u["post"] == 0]["depeg_pct"].mean(), 4), "usdc_post": r(_u[_u["post"] == 1]["depeg_pct"].mean(), 4),
    "comparison_pre": r(_c[_c["post"] == 0]["depeg_pct"].mean(), 4),
    "comparison_post": r(_c[_c["post"] == 1]["depeg_pct"].mean(), 4)}
_rd = t6f["raw_decomposition_pct"]
rep = {}
for k, (b, s, p, n) in LOG_T6.items():
    o = t6f[k]
    rep[k] = bool(near(o["beta"], b) and (s is None or near(o["se"], s)) and
                  (p is None or near(o["p_clusterT_df_Gminus1"], p)) and (n is None or o["N"] == n))
rep["usdc_pre_67_post_78"] = t6f["usdc_pre_post_rows"] == [67, 78]
rep["comparison_pre_337_post_525"] = t6f["comparison_pre_post_rows"] == [337, 525]
rep["raw_decomposition_usdc_0.0470_-3.1890_comparison_0.0017_0.8449"] = bool(
    near(_rd["usdc_pre"], 0.0470) and near(_rd["usdc_post"], -3.1890) and near(_rd["comparison_pre"], 0.0017)
    and near(_rd["comparison_post"], 0.8449))
t6f["reproduces_of_record_log"] = rep
_ckey = set(zip(pn["token"], pn["timestamp"]))
_fkey = set(zip(pf["token"], pf["timestamp"]))
_only_c, _only_f = sorted(_ckey - _fkey, key=lambda k: (k[1], k[0])), sorted(_fkey - _ckey, key=lambda k: (k[1], k[0]))
t6f["window_shift"] = {
    "rows_only_in_committed_window": len(_only_c), "rows_only_in_frozen_window": len(_only_f),
    "rows_only_in_committed_window_by_token": {t: sum(1 for k in _only_c if k[0] == t) for t in sorted(pn["token"].unique())},
    "rows_only_in_frozen_window_by_token": {t: sum(1 for k in _only_f if k[0] == t) for t in sorted(pf["token"].unique())},
    "hours_only_in_committed_window_utc": sorted({str(k[1]) for k in _only_c}),
    "hours_only_in_frozen_window_utc": sorted({str(k[1]) for k in _only_f}),
    "col_d_rows_removed_by_shift": sum(1 for k in _only_c if k[0] != "BUSD"),
    "col_d_rows_added_by_shift": sum(1 for k in _only_f if k[0] != "BUSD"),
    "col_d_rows_net_frozen_minus_committed": int((pf["token"] != "BUSD").sum() - (pn["token"] != "BUSD").sum())}
t6f["other_frozen_narrow_window_flags"] = {
    "equation1_code_dependency.of_record_replicates_table3_contagion_corrected_csv":
        R["equation1_code_dependency"]["of_record_replicates_table3_contagion_corrected_csv"],
    "dose_response.of_record_replicates_table4_dose_corrected_csv":
        R["dose_response"]["of_record_replicates_table4_dose_corrected_csv"],
    "clii_narrow.of_record_replicates_table_clii_corrected_csv": R["clii_narrow"]["of_record_replicates_table_clii_corrected_csv"],
    "cross_sectional_placebos.feb17_replicates_gate_summary": R["cross_sectional_placebos"]["feb17_replicates_gate_summary"],
    "cross_sectional_placebos.silvergate_replicates_gate_summary":
        R["cross_sectional_placebos"]["silvergate_replicates_gate_summary"]}
R["table6_frozen_window"] = t6f

print(json.dumps(R, indent=1))
json.dump(R, open(OUT, "w"), indent=1)
print(f"\nwrote {OUT.name}")
