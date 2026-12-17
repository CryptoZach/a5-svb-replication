"""A5 Phase D, task D2b: drop-Signature-exposed-controls robustness rerun.

Motivation (D2 issuer-exposure research, 2026-06-10): two col D control tokens carried
direct Signature Bank exposure in March 2023:
  TUSD: ~$800M (~40% of bank balances) in actual reserve DEPOSITS at Signature
        (real-time attestation, The Network Firm; HIGH confidence) -> unambiguous drop.
  USDP: Paxos entity held $250M at Signature; corporate-vs-reserve split undisclosed;
        >90% of reserves in T-bills/repo (HIGH amount, MEDIUM classification) ->
        ambiguous, so run both with and without USDP per task instruction.
  USDT, GUSD: explicit issuer zero statements at Signature -> retained.
  DAI, FRAX: structural zero direct bank exposure (no fiat accounts); their USDC
        channel is the paper's modeled code-level contagion -> retained.

Specs mirror the committed archive exactly:
  Panel clean (clii_hac_extensions.py / ri_verify.py / phase2_inference.py):
    drop MIM, LUSD; drop USDC rows with price < 0.80.
  Col D conventions: +-72h around EVENT = 2023-03-10 21:00 UTC; BUSD excluded;
    OLS depeg_pct ~ treated*post; cluster ~token; p from t with df = G-1.
  RI (ri_verify.py): per-token placebo DiD point estimates (unclustered OLS,
    depeg_pct ~ tr + post + di); p = #(|beta_t| >= |beta_USDC|)/G including USDC;
    achievable-p floor = 1/G under this convention (1/(G-1) also reported per task wording).
  Conley-Taber (phase2_inference.py): control placebo effects, CENTERED; 90% interval
    = [b_usdc - q95(centered), b_usdc - q05(centered)]; run when >= 4 controls remain.

Run: cd <replication>/data && python3 ../signature_robustness.py
Output: <replication>/signature_robustness.json (also printed to stdout)
"""
import json
import numpy as np
import pandas as pd
import statsmodels.formula.api as smf
from scipy import stats

DATA = "svb_did_panel_hourly.csv"
OUT = str(__import__("pathlib").Path(__file__).resolve().parent / "signature_robustness.json")

panel = pd.read_csv(DATA, parse_dates=["timestamp"])
pc = panel[~panel["token"].isin(["MIM", "LUSD"])].copy()
pc = pc[~((pc["token"] == "USDC") & (pc["price"] < 0.80))]
EVENT = pd.Timestamp("2023-03-10 21:00:00")
pn = pc[(pc["timestamp"] >= EVENT - pd.Timedelta(hours=72)) &
        (pc["timestamp"] <= EVENT + pd.Timedelta(hours=72))].dropna(subset=["depeg_pct"])
base = pn[pn["token"] != "BUSD"].copy()  # col D pool: USDC + USDT GUSD USDP TUSD DAI FRAX


def did_cluster(d):
    """Col D DiD: OLS depeg_pct ~ treated*post, cluster ~token, t df = G-1."""
    m = smf.ols("depeg_pct ~ treated*post", data=d).fit(
        cov_type="cluster", cov_kwds={"groups": d["token"]}, use_t=False)
    G = d["token"].nunique()
    b, se = m.params["treated:post"], m.bse["treated:post"]
    p = 2 * stats.t.sf(abs(b / se), df=G - 1)
    return {"beta": round(b, 3), "se": round(se, 3), "t": round(b / se, 3),
            "p_clusterT_df_Gminus1": round(p, 4), "N": int(m.nobs), "G": G,
            "tokens": sorted(d["token"].unique())}


def placebo_beta(tt, d):
    """ri_verify.py / phase2_inference.py placebo DiD point estimate."""
    dd = d.copy()
    dd["tr"] = (dd["token"] == tt).astype(int)
    dd["di"] = dd["tr"] * dd["post"]
    return smf.ols("depeg_pct ~ tr + post + di", data=dd).fit().params["di"]


def ri_block(d):
    """Randomization inference per ri_verify.py convention."""
    toks = sorted(d["token"].unique())
    G = len(toks)
    betas = {t: placebo_beta(t, d) for t in toks}
    real = betas["USDC"]
    order = sorted(toks, key=lambda t: -abs(betas[t]))
    rank = order.index("USDC") + 1
    n_ge = sum(abs(betas[t]) >= abs(real) for t in toks)
    return {"per_token_placebo_betas": {t: round(betas[t], 3) for t in order},
            "usdc_beta": round(real, 3), "abs_rank": rank, "G": G,
            "ri_p": round(n_ge / G, 3), "ri_p_fraction": f"{n_ge}/{G}",
            "floor_1_over_G": round(1 / G, 3),
            "floor_1_over_Gminus1": round(1 / (G - 1), 3)}, betas


def conley_taber(betas, toks):
    """phase2_inference.py centered 90% interval from control placebo spread."""
    b_usdc = betas["USDC"]
    pl = np.array([betas[t] for t in toks if t != "USDC"])
    c = pl - pl.mean()
    qlo, qhi = np.quantile(c, [0.05, 0.95])
    lo, hi = b_usdc - qhi, b_usdc - qlo
    return {"n_controls": int(len(pl)),
            "placebo_effects": [round(v, 3) for v in pl],
            "placebo_mean": round(pl.mean(), 3),
            "placebo_sd": round(pl.std(ddof=1), 3),
            "ci90_centered": [round(lo, 2), round(hi, 2)],
            "covers_zero": bool(lo <= 0 <= hi)}


def run_spec(label, drop, why):
    d = base[~base["token"].isin(drop)].copy()
    out = {"label": label, "dropped_controls": drop, "drop_rationale": why,
           "did_colD": did_cluster(d)}
    ri, betas = ri_block(d)
    out["randomization_inference"] = ri
    toks = sorted(d["token"].unique())
    n_ctrl = len(toks) - 1
    if n_ctrl >= 4:
        out["conley_taber"] = conley_taber(betas, toks)
    else:
        out["conley_taber"] = {"skipped": True,
                               "reason": f"only {n_ctrl} controls remain (< 4)"}
    return out


R = {"task": "D2b drop-Signature-exposed-controls rerun",
     "as_of": "2026-06-10",
     "panel": DATA,
     "conventions": ("narrow +-72h window around 2023-03-10 21:00 UTC; BUSD excluded; "
                     "OLS depeg_pct ~ treated*post; cluster ~token; t df = G-1; "
                     "RI per ri_verify.py (p = count/G incl. USDC; floor 1/G); "
                     "Conley-Taber per phase2_inference.py (centered placebo quantiles)"),
     "specs": []}

R["specs"].append(run_spec(
    "Full col D (of-record sanity; expect -1.70 / 0.659 / p 0.0417 / N 860 / G 7)",
    [], "no drops; reproduction anchor"))
R["specs"].append(run_spec(
    "Spec A: drop TUSD (primary Signature-drop spec)",
    ["TUSD"],
    "TUSD ~$800M (~40% of bank balances) in reserve deposits at Signature per "
    "real-time attestation; unambiguous direct failed-bank exposure (HIGH confidence)"))
R["specs"].append(run_spec(
    "Spec B: drop TUSD + USDP (strict Signature-drop spec)",
    ["TUSD", "USDP"],
    "USDP added: Paxos entity held $250M at Signature; corporate-vs-reserve split "
    "undisclosed (MEDIUM classification confidence), so run both with and without"))

with open(OUT, "w") as f:
    json.dump(R, f, indent=1)
print(json.dumps(R, indent=1))
