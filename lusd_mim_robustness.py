"""A5 robustness: excluded-token-restored specifications (LUSD, MIM, BUSD).

Motivation: the preferred narrow-window DiD (Table 3 column D) estimates on seven
tokens. MIM and LUSD are excluded everywhere as data-quality drops (LUSD carries a
thin-venue VWAP artifact hour, 2023-02-15 21:00 UTC at ~$45.58; MIM has sparse
hourly coverage) and BUSD is excluded as Paxos-confounded (the February 2023 NYDFS
wind-down order). This script restores the excluded tokens one block at a time and
re-estimates the identical narrow-window OLS DiD, so a reader can verify the
headline does not depend on the exclusions:

  D (gate)  preferred seven: USDC, USDT, GUSD, USDP, TUSD, DAI, FRAX   (G = 7)
  F         preferred + LUSD                                           (G = 8)
  G         preferred + LUSD + MIM                                     (G = 9)
  H         all ten: preferred + LUSD + MIM + BUSD                     (G = 10)

Uniform sample rules for every spec (exactly the master_analysis.py recipe; the
ONLY thing that varies across specs is the token set):
  1. drop USDC rows with price < 0.80 (bad-print filter);
  2. keep timestamp within +-72 hours of EVENT = 2023-03-10 21:00 UTC, inclusive;
  3. drop rows with missing depeg_pct.
No other filter is applied. In particular NO price or outlier filter is applied to
the restored tokens, so their narrow-window observations enter exactly as committed.

Estimator, identical across specs (column D conventions): OLS depeg_pct ~
treated*post with no fixed effects; cluster-robust SEs by token; p from t with
df = G-1 (fixest small-cluster convention).

GATE: the script hard-fails unless column D reproduces the committed-panel headline
(beta -1.70 and SE 0.66 at two decimals; p 0.042 at three decimals; N 860 and G 7
exact). The extended specs are only meaningful on an exact reproduction base.

Also verified and reported: the LUSD artifact hour sits OUTSIDE the estimation
window (event hour -552, checked empirically against the window bounds); per-token
narrow-window row counts; restored-token (LUSD, MIM, BUSD) narrow-window depeg
summaries with pre/post means, so each spec's movement is interpretable from the
JSON alone.

Deterministic (pure OLS, no randomness). The panel path is anchored at this
script's own directory (replication/), so it runs from anywhere:
    python3 replication/lusd_mim_robustness.py
(the README-standard `cd data && python3 ../lusd_mim_robustness.py` also works).
Output: replication/lusd_mim_robustness.json (also printed to stdout).
"""
import json
from pathlib import Path

import pandas as pd
import statsmodels.formula.api as smf
from scipy import stats

REPL = Path(__file__).resolve().parent               # replication/
PANEL = REPL / "data" / "svb_did_panel_hourly.csv"
OUT = REPL / "lusd_mim_robustness.json"

EVENT = pd.Timestamp("2023-03-10 21:00:00")
LO, HI = EVENT - pd.Timedelta(hours=72), EVENT + pd.Timedelta(hours=72)
PREFERRED = ["USDC", "USDT", "GUSD", "USDP", "TUSD", "DAI", "FRAX"]
ARTIFACT_TS = pd.Timestamp("2023-02-15 21:00:00")    # known LUSD bad-VWAP hour

panel = pd.read_csv(PANEL, parse_dates=["timestamp"])

# Uniform clean rules (master_analysis.py recipe), applied before any token-set
# choice; row-wise filters commute, so the D subset below equals master's pref.
pc = panel[~((panel["token"] == "USDC") & (panel["price"] < 0.80))]
pn = pc[(pc["timestamp"] >= LO) & (pc["timestamp"] <= HI)].dropna(subset=["depeg_pct"]).copy()


def did_cluster(d):
    """Column D DiD: OLS depeg_pct ~ treated*post, cluster ~token, p from t df = G-1."""
    m = smf.ols("depeg_pct ~ treated*post", data=d).fit(
        cov_type="cluster", cov_kwds={"groups": d["token"]})
    G = d["token"].nunique()
    b, se = m.params["treated:post"], m.bse["treated:post"]
    p = 2 * stats.t.sf(abs(b / se), df=G - 1)
    disp = {"beta": round(b, 4), "se": round(se, 4), "t": round(b / se, 3),
            "df": G - 1, "p_clusterT_df_Gminus1": round(p, 4),
            "N": int(m.nobs), "G": G, "tokens": sorted(d["token"].unique())}
    return disp, (b, se, p)


def run_spec(key, tokens, label):
    d = pn[pn["token"].isin(tokens)].copy()
    disp, raw = did_cluster(d)
    return {"key": key, "label": label, "did_colD": disp}, raw


# ---------- Gate: exact column D reproduction ----------
specD, (bD, seD, pD) = run_spec("D", PREFERRED,
                                "preferred seven (gate anchor, Table 3 column D)")
gate = {"expected": {"beta_2dp": -1.70, "se_2dp": 0.66, "p_3dp": 0.042,
                     "N": 860, "G": 7},
        "observed": {"beta_2dp": round(bD, 2), "se_2dp": round(seD, 2),
                     "p_3dp": round(pD, 3),
                     "N": specD["did_colD"]["N"], "G": specD["did_colD"]["G"]},
        "tokens": specD["did_colD"]["tokens"]}
gate["pass"] = bool(gate["observed"] == gate["expected"]
                    and gate["tokens"] == sorted(PREFERRED))
if not gate["pass"]:
    print(json.dumps({"gate_colD": gate}, indent=1))
    raise SystemExit("GATE FAIL: column D did not reproduce the committed-panel "
                     "headline; extended specs not run, no JSON written.")

# ---------- Extended specs: restore the excluded tokens block by block ----------
specs = [specD]
for key, tokens, label in [
        ("F", PREFERRED + ["LUSD"], "preferred + LUSD (G = 8)"),
        ("G", PREFERRED + ["LUSD", "MIM"], "preferred + LUSD + MIM (G = 9)"),
        ("H", PREFERRED + ["LUSD", "MIM", "BUSD"],
         "all ten tokens: preferred + LUSD + MIM + BUSD (G = 10)")]:
    s, _ = run_spec(key, tokens, label)
    specs.append(s)

# ---------- LUSD artifact-hour check (must be OUTSIDE the window) ----------
art_rows = panel[(panel["token"] == "LUSD") & (panel["timestamp"] == ARTIFACT_TS)]
lusd_win = pn[pn["token"] == "LUSD"]
artifact = {"timestamp_utc": str(ARTIFACT_TS),
            "present_in_raw_panel": bool(len(art_rows)),
            "raw_panel_price": (round(float(art_rows["price"].iloc[0]), 4)
                                if len(art_rows) else None),
            "raw_panel_hours_from_event": (int(art_rows["hours_from_event"].iloc[0])
                                           if len(art_rows) else None),
            "window_lo": str(LO), "window_hi": str(HI),
            "in_narrow_window": bool(LO <= ARTIFACT_TS <= HI),
            "lusd_rows_in_window_at_artifact_ts": int(
                (lusd_win["timestamp"] == ARTIFACT_TS).sum()),
            "lusd_max_price_in_window": round(float(lusd_win["price"].max()), 4),
            "lusd_max_abs_depeg_in_window_pp": round(
                float(lusd_win["depeg_pct"].abs().max()), 3)}

# ---------- Narrow-window coverage and restored-token depeg summaries ----------
token_rows = {t: int(n) for t, n in pn["token"].value_counts().sort_index().items()}
win_stats = {}
for t in ["LUSD", "MIM", "BUSD"]:
    d = pn[pn["token"] == t]
    s = d["depeg_pct"]
    win_stats[t] = {"n": int(len(s)), "mean_pp": round(float(s.mean()), 3),
                    "min_pp": round(float(s.min()), 3),
                    "max_pp": round(float(s.max()), 3),
                    "pre_mean_pp": round(float(d.loc[d["post"] == 0, "depeg_pct"].mean()), 3),
                    "post_mean_pp": round(float(d.loc[d["post"] == 1, "depeg_pct"].mean()), 3)}

# ---------- Added 2026-12-17 (v3.8): the same specs under the artifact screen ----------
# Rows S2:005:91 and S2:005:97 of the OpenAI reads take-in: Section 4.1's artifact screen (drop any hourly VWAP more
# than 20 percent from par, every token; control_peg_contagion.py section 11, ART = 20.0, |depeg_pct| <= 20) applied
# to rows D, F, G and H, so Table A4's unscreened restored rows can be read beside screened ones. Row D has no
# artifact row in the window, so it must reproduce the gate exactly. Written with: Claude Code pid 217603
# (claude-opus-5-5, linux192).
ART = 20.0
specs_art = []
for key, tokens, label in [
        ("D", PREFERRED, "preferred seven"),
        ("F", PREFERRED + ["LUSD"], "preferred + LUSD (G = 8)"),
        ("G", PREFERRED + ["LUSD", "MIM"], "preferred + LUSD + MIM (G = 9)"),
        ("H", PREFERRED + ["LUSD", "MIM", "BUSD"], "all ten tokens (G = 10)")]:
    d = pn[pn["token"].isin(tokens)]
    gone = d[d["depeg_pct"].abs() > ART]
    disp, _ = did_cluster(d[d["depeg_pct"].abs() <= ART].copy())
    specs_art.append({"key": key, "label": label + ", artifact screen", "did_colD": disp,
                      "rows_removed": int(len(gone)),
                      "removed": [{"token": r.token, "hours_from_event": int(r.hours_from_event),
                                   "price": round(float(r.price), 4), "depeg_pct": round(float(r.depeg_pct), 3)}
                                  for r in gone.sort_values(["token", "hours_from_event"]).itertuples()]})
if specs_art[0]["did_colD"] != specD["did_colD"]:
    raise SystemExit("artifact-screen row D does not reproduce the gate row D")

R = {"task": ("excluded-token-restored robustness for the narrow-window preferred "
              "DiD (specs F, G, H), gated on exact column D reproduction"),
     "as_of": "2026-07-10",
     "panel": "data/svb_did_panel_hourly.csv",
     "uniform_clean_rules": ("drop USDC rows with price < 0.80; keep timestamp "
                             "within +-72h of 2023-03-10 21:00 UTC, inclusive; "
                             "drop rows with missing depeg_pct; the token set is "
                             "the only thing varied across specs"),
     "estimator": ("OLS depeg_pct ~ treated*post, no fixed effects; "
                   "cluster-robust by token; p from t with df = G-1"),
     "gate_colD": gate,
     "specs": specs,
     "lusd_artifact_hour": artifact,
     "narrow_window_token_rows": token_rows,
     "restored_token_narrow_window_depeg_pp": win_stats,
     "artifact_screen_rule": ("added 2026-12-17: drop any row with |depeg_pct| > 20 (hourly VWAP more than 20 "
                              "percent from par), every token, as in control_peg_contagion.py section 11; "
                              "otherwise the same sample and estimator as specs"),
     "specs_artifact_screen": specs_art}

with open(OUT, "w") as f:
    json.dump(R, f, indent=1)
print(json.dumps(R, indent=1))
