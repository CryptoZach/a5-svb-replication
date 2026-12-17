"""A5 Phase D, task D4: Honest-DiD style relative-magnitudes bounds (Rambachan and Roth 2023)
on the event-study trough at hour +10 and on the +49 recovery-break contrast.

Pure-Python transparent implementation (no R, no HonestDiD import). This is
IDENTIFICATION-ROBUSTNESS ARITHMETIC on point estimates, not a delta-method CI:
with G = 7 token clusters the coefficient vcov is shaky, so we deliberately do
not propagate sampling uncertainty into the bounds.

Event-study spec recomputed EXACTLY per the of-record archive
(master_analysis.py, replication/ of 2026-06-08):
  panel  : svb_did_panel_hourly.csv
  clean  : drop MIM, LUSD; drop USDC rows with price < 0.80
  window : EVENT +- 72h, EVENT = 2023-03-10 21:00 UTC; dropna depeg_pct; exclude BUSD
  spec   : depeg_pct ~ sum_b 1[hours_binned=b]*treated + C(token), ref bin b = -1
           (i(hours_binned, treated, ref=-1) | token), cluster by token (vcov not used here)
  gates  : trough -9.77 at +10; 71 pre coefs; pre |mean| 0.03

Relative-magnitudes logic (RR 2023, Delta^RM(Mbar)):
  beta_k = tau_k + delta_k (post), beta_s = delta_s (pre), delta_{-1} = 0 normalized.
  Restriction: |delta_{t+1} - delta_t| <= Mbar * V for all post steps, where
  V = max observed consecutive pre-period coefficient change. We compute V over the
  71 pre coefficients AUGMENTED with the reference-period zero at bin -1 (72 values,
  71 consecutive diffs), so the step into the reference period is included, matching
  RR's use of all observed pre-period first differences under delta_{-1} = 0.

Accumulation rule (stated and justified):
  Under Delta^RM the worst-case violation accumulates linearly: |delta_k| <=
  (k+1) * Mbar * V at post bin k, because there are k+1 consecutive steps from the
  reference bin -1 to bin k (-1 -> 0, 0 -> 1, ..., k-1 -> k), each bounded by Mbar*V.
  STRICT rule for hour +10: 11 steps. The task brief's [beta -+ Mbar*V*10] uses 10
  steps (accumulation from event onset, bin 0); we report it as the task-stated
  variant. We also report the per-period bound WITHOUT accumulation (bound Mbar*V*1),
  labeled the conservative single-period variant per the brief; note it yields the
  NARROWEST identified set (it bounds only the last step, so it understates the
  worst-case accumulated violation; the strict 11-step set is the honest one).

+49 recovery-break operationalization (tractable mapping):
  The of-record +49 claim is a segmented-regression break (Chow F(2,69)=7.41
  p=0.0012; HAC joint Wald F(2,69)=12.71) in USDC's own post-event path, not a single
  event-study coefficient. Strict RM accumulation from ref -1 to bin +49 spans 50
  steps and bounds the LEVEL, which is uninformative for a local-break claim. The
  tractable analog: the local event-study contrast C = mean(beta_{+50..+55}) -
  mean(beta_{+43..+48}) (6h windows flanking the FDIC bin +49, announcement bin
  excluded). Under Delta^RM a smooth violation moves the two window means apart by at
  most Mbar*V per step times the separation of window centers (52.5 - 45.5 = 7 steps),
  so the identified set for the break contrast is [C - 7*Mbar*V, C + 7*Mbar*V].
Breakdown Mbar = smallest Mbar at which the identified set first includes zero
  = |estimate| / (V * steps).
"""
import json
import numpy as np
import pandas as pd
import statsmodels.formula.api as smf

DATA = "svb_did_panel_hourly.csv"
OUT = str(__import__("pathlib").Path(__file__).resolve().parent / "honest_bounds.json")

# ---------- 1. Recompute event-study coefficients exactly per of-record spec ----------
panel = pd.read_csv(DATA, parse_dates=["timestamp"])
pc = panel[~panel["token"].isin(["MIM", "LUSD"])].copy()
pc = pc[~((pc["token"] == "USDC") & (pc["price"] < 0.80))]
EVENT = pd.Timestamp("2023-03-10 21:00:00")
pn = pc[(pc["timestamp"] >= EVENT - pd.Timedelta(hours=72)) &
        (pc["timestamp"] <= EVENT + pd.Timedelta(hours=72))].dropna(subset=["depeg_pct"])
pref = pn[pn["token"] != "BUSD"].copy()

es = pref.copy()
es["hb"] = es["hours_binned"].astype(int)
def safe(b):
    return ("bn" + str(-b)) if b < 0 else ("bp" + str(b))
bvals = sorted(b for b in es["hb"].unique() if b != -1)
import warnings
with warnings.catch_warnings():
    warnings.simplefilter("ignore")
    for b in bvals:
        es[safe(b) + "_tr"] = (es["hb"] == b).astype(int) * es["treated"]
trcols = [safe(b) + "_tr" for b in bvals]
formula = "depeg_pct ~ " + " + ".join(trcols) + " + C(token)"
mes = smf.ols(formula, data=es).fit(cov_type="cluster", cov_kwds={"groups": es["token"]})
def unsafe(c):
    s = c.replace("_tr", "")
    return -int(s[2:]) if s.startswith("bn") else int(s[2:])
coefs = {unsafe(c): float(mes.params[c]) for c in trcols if c in mes.params}

pre = {k: v for k, v in coefs.items() if k < 0}      # bins -72..-2 (ref -1 omitted)
post = {k: v for k, v in coefs.items() if k >= 0}
trough_k = min(post, key=lambda k: post[k])
trough_beta = post[trough_k]
gates = {
    "trough_k": trough_k,
    "trough_beta": round(trough_beta, 2),
    "n_pre_coefs": len(pre),
    "pre_mean_abs": round(float(np.mean([abs(v) for v in pre.values()])), 3),
}
assert trough_k == 10, f"trough bin {trough_k} != 10"
assert abs(round(trough_beta, 2) - (-9.77)) < 0.005, f"trough {trough_beta} != -9.77"
assert len(pre) == 71, f"n pre coefs {len(pre)} != 71"
assert gates["pre_mean_abs"] == 0.03, f"pre |mean| {gates['pre_mean_abs']} != 0.03"

# ---------- 2. V = max consecutive pre-period coefficient change ----------
pre_keys = sorted(pre)                       # -72 .. -2
seq_with_ref = [pre[k] for k in pre_keys] + [0.0]   # delta_{-1} = 0 appended
diffs_with_ref = np.abs(np.diff(seq_with_ref))      # 71 consecutive diffs incl. step into ref
V = float(np.max(diffs_with_ref))
V_argmax_step = int(pre_keys[int(np.argmax(diffs_with_ref))])  # left endpoint of max step
diffs_no_ref = np.abs(np.diff([pre[k] for k in pre_keys]))     # 70 diffs, ref step excluded
V_no_ref = float(np.max(diffs_no_ref))

# ---------- 3. Identified sets and breakdown Mbar for the trough at +10 ----------
def bounds_block(beta, steps, V, label):
    grid = {}
    for M in (0.5, 1.0, 2.0, 5.0):
        h = M * V * steps
        grid[f"Mbar_{M}"] = {"lower": round(beta - h, 3), "upper": round(beta + h, 3),
                             "includes_zero": bool(beta - h <= 0.0 <= beta + h)}
    return {"label": label, "estimate_pp": round(beta, 3), "steps": steps,
            "half_width_per_unit_Mbar": round(V * steps, 4),
            "identified_set_rule": f"[beta - Mbar*V*{steps}, beta + Mbar*V*{steps}]",
            "breakdown_Mbar_set_includes_zero": round(abs(beta) / (V * steps), 2),
            "identified_sets": grid}

trough_blocks = {
    "strict_RR_accumulation_11_steps": bounds_block(
        trough_beta, 11, V,
        "strict RR linear accumulation: 11 consecutive steps from ref bin -1 to bin +10"),
    "task_stated_10_steps": bounds_block(
        trough_beta, 10, V,
        "task-brief rule: accumulation from event onset (bin 0), 10 steps"),
    "conservative_single_period_no_accumulation": bounds_block(
        trough_beta, 1, V,
        "per-period bound without accumulation (narrowest set; understates worst case)"),
}

# ---------- 4. +49 recovery-break contrast (tractable local analog) ----------
pre_win = [post[k] for k in range(43, 49) if k in post]
post_win = [post[k] for k in range(50, 56) if k in post]
plus49 = None
if len(pre_win) == 6 and len(post_win) == 6:
    contrast = float(np.mean(post_win) - np.mean(pre_win))
    plus49 = bounds_block(
        contrast, 7, V,
        "local break contrast mean(beta+50..+55) - mean(beta+43..+48); window centers 7 steps apart")
    plus49["operationalization_note"] = (
        "Of-record +49 claim is a segmented-regression break (Chow F(2,69)=7.41 p=0.0012; "
        "HAC joint Wald F(2,69)=12.71); strict RM level-accumulation over 50 steps is "
        "uninformative for a local break, so the bound is applied to the flanking-window "
        "event-study contrast instead.")
    plus49["window_means"] = {"pre_43_48": round(float(np.mean(pre_win)), 3),
                              "post_50_55": round(float(np.mean(post_win)), 3)}

# ---------- 5. Output ----------
caveat = ("FEW-TREATED-UNITS CAVEAT: G = 7 token clusters with a single treated unit; "
          "the event-study coefficient vcov is shaky, so these bounds are reported as "
          "identification-robustness arithmetic on point estimates (how large relative "
          "pre-trend violations would have to be to overturn the sign), NOT as a "
          "delta-method confidence interval per Rambachan and Roth (2023).")

result = {
    "task": "A5 Phase D D4: relative-magnitudes honest bounds (RR 2023 Delta^RM)",
    "spec": ("event study: depeg_pct ~ i(hours_binned, treated, ref=-1) + token FE; "
             "panel clean: drop MIM/LUSD, drop USDC price<0.80; window +-72h around "
             "2023-03-10 21:00 UTC; BUSD excluded; G=7; cluster-by-token vcov NOT used "
             "(point-estimate arithmetic only)"),
    "of_record_gates_reproduced": gates,
    "V_max_abs_consecutive_pre_change_pp": round(V, 4),
    "V_definition": ("max |beta_{s+1} - beta_s| over the 71 observed pre coefficients "
                     "augmented with the reference-period zero at bin -1 (71 diffs); "
                     "step into ref included per delta_{-1}=0 normalization"),
    "V_argmax_left_bin": V_argmax_step,
    "V_excluding_ref_step_pp": round(V_no_ref, 4),
    "trough_plus10": trough_blocks,
    "recovery_break_plus49": plus49,
    "caveat": caveat,
}
with open(OUT, "w") as f:
    json.dump(result, f, indent=1)
print(json.dumps(result, indent=1))
print()
print(caveat)
