"""A5 Task D1: break-date placebo distribution / sup-F (referee M4 core)
plus minute-level placebo-announcement randomization.

Run from the replication data/ directory (same convention as clii_hac_extensions.py):
  cd data && python3 ../supf_break_placebo.py
Reads: svb_did_panel_hourly.csv, usdc_minute_vwap.csv
Writes: supf_results.json next to this script.

Part 1 (hourly sup-F): USDC post-event path (+0..+72h, N=73), spec frozen to
clii_hac_extensions.py section 3: depeg_pct ~ t + post_b + t_b with candidate break
hour b. At every candidate b in the 15 percent trimmed set (b/72 in [0.15, 0.85],
integer hours +11..+61) compute:
  (a) classical Chow F = ((SSR_r - SSR_f)/2) / (SSR_f/(N-4)), df (2, 69)
  (b) HAC (Newey-West maxlag 5) joint Wald F on (post_b, t_b), df (2, 69)
Panel-clean rules mirrored exactly: drop MIM/LUSD; drop USDC price < 0.80;
narrow window EVENT +-72h; dropna depeg_pct; EVENT 2023-03-10 21:00 UTC;
FDIC anchor 2023-03-12 22:00 UTC = hour +49 (announcement ~22:15 UTC).

Part 1c (Andrews comparison): asymptotic sup-W critical values for p restrictions
and pi0 = 0.15 simulated directly from the Andrews (1993, Econometrica 61(4))
limit process sup_{pi in [0.15, 0.85]} BB_p(pi)'BB_p(pi) / (pi(1-pi)) with BB_p a
p-dimensional Brownian bridge. Validation anchor: published p=1, pi0=0.15, 5
percent sup-F critical value 8.85 (Andrews 1993 Table I, as reproduced in Zivot,
Lectures on Structural Change, 2003, Section 4.2). p=2 values are reported from
the same simulation; F form = sup-W / 2.

Part 2 (minute randomization): usdc_minute_vwap.csv, depeg_pct = (vwap - 1)*100.
Of-record anchor (master_analysis.py lines 85-93): FDIC = 2023-03-12 22:00 UTC,
contrast = mean(depeg, [t, t+6h)) - mean(depeg, [t-6h, t)) = 2.81pp
(post -1.06, pre -3.87). Same contrast at every feasible placebo minute with full
6h buffers inside the data window; randomization p = share of placebo minutes
with contrast >= actual. 22:15 (exact announcement minute) reported as sensitivity.

Part 3 (added 2026-12-17, v3.8; descriptive): the minute path from the 22:15
announcement to the PSM's reopening, read from dai_psm_svb_state.json as the first
autoline increase after the announcement (23:37:47 UTC March 12), with the share of
the rise to the end of the six-hour window that came before the reopening
(minute_path_backstop_to_psm_reopening). Reads ../dai_psm_svb_state.json.
"""
import json
import warnings
from pathlib import Path

import numpy as np
import pandas as pd

warnings.filterwarnings("ignore", category=Warning, module="statsmodels")
from scipy import stats
import statsmodels.formula.api as smf

DATA = "svb_did_panel_hourly.csv"
MINUTE = "usdc_minute_vwap.csv"
OUT = str(Path(__file__).resolve().parent / "supf_results.json")
R = {}

EVENT = pd.Timestamp("2023-03-10 21:00:00")
FDIC = pd.Timestamp("2023-03-12 22:00:00")   # of-record v2 anchor, hour +49
ANNOUNCE_MIN = pd.Timestamp("2023-03-12 22:15:00")  # exact announcement minute

# ---------------------------------------------------------------- Part 1
panel = pd.read_csv(DATA, parse_dates=["timestamp"])
pc = panel[~panel["token"].isin(["MIM", "LUSD"])].copy()
pc = pc[~((pc["token"] == "USDC") & (pc["price"] < 0.80))]
pn = pc[(pc["timestamp"] >= EVENT - pd.Timedelta(hours=72)) &
        (pc["timestamp"] <= EVENT + pd.Timedelta(hours=72))].dropna(subset=["depeg_pct"])
u = pn[pn["token"] == "USDC"].sort_values("timestamp").copy()
upost = u[u["timestamp"] >= EVENT].copy()
upost["t"] = (upost["timestamp"] - EVENT).dt.total_seconds() / 3600
N = len(upost)
assert N == 73, f"expected N=73 post-event USDC hours, got {N}"

# 15 percent trimming over t in [0, 72]: b/72 in [0.15, 0.85] -> integer hours 11..61
candidates = [b for b in range(0, 73) if 0.15 <= b / 72 <= 0.85]
assert candidates[0] == 11 and candidates[-1] == 61

m_restr = smf.ols("depeg_pct ~ t", data=upost).fit()
rows = []
for b in candidates:
    d = upost.copy()
    d["post_b"] = (d["t"] >= b).astype(int)
    d["t_b"] = d["t"] * d["post_b"]
    m_full = smf.ols("depeg_pct ~ t + post_b + t_b", data=d).fit()
    chow_F = ((m_restr.ssr - m_full.ssr) / 2) / (m_full.ssr / (m_full.nobs - 4))
    m_hac = smf.ols("depeg_pct ~ t + post_b + t_b", data=d).fit(
        cov_type="HAC", cov_kwds={"maxlags": 5})
    w = m_hac.wald_test("(post_b = 0), (t_b = 0)", use_f=True, scalar=True)
    rows.append({"break_hour": b,
                 "chow_F": round(float(chow_F), 4),
                 "hac_wald_F": round(float(w.statistic), 4)})

fpath = pd.DataFrame(rows)


def local_maxima(s):
    out = []
    v = s.values
    for i in range(len(v)):
        lo = v[i - 1] if i > 0 else -np.inf
        hi = v[i + 1] if i < len(v) - 1 else -np.inf
        if v[i] > lo and v[i] > hi:
            out.append(int(fpath["break_hour"].iloc[i]))
    return out


for col, key in [("chow_F", "chow"), ("hac_wald_F", "hac")]:
    arg = fpath.loc[fpath[col].idxmax()]
    at49 = float(fpath.loc[fpath["break_hour"] == 49, col].iloc[0])
    rank49 = int((fpath[col] >= at49).sum())  # 1 = largest
    second = fpath[fpath["break_hour"] >= 25]
    arg2 = second.loc[second[col].idxmax()]
    R[f"supf_{key}"] = {
        "argmax_hour": int(arg["break_hour"]),
        "sup_F": float(arg[col]),
        "F_at_49": at49,
        "rank_of_49_among_51_candidates": rank49,
        "local_maxima_hours": local_maxima(fpath[col]),
        "post_trough_argmax_hour_25_61": int(arg2["break_hour"]),
        "post_trough_max_F_25_61": float(arg2[col]),
        "n_candidates": int(len(fpath)),
    }
R["f_path"] = rows

# ---- Part 1c: Andrews (1993) asymptotic sup-W critical values via Monte Carlo
rng = np.random.default_rng(20260610)
T_GRID, REPS, CHUNK = 2000, 100_000, 5_000
lam = np.arange(1, T_GRID) / T_GRID
keep = (lam >= 0.15) & (lam <= 0.85)
lam_k = lam[keep]
sup1, sup2 = [], []
for _ in range(REPS // CHUNK):
    z = rng.standard_normal((CHUNK, 2, T_GRID)) / np.sqrt(T_GRID)
    W = np.cumsum(z, axis=2)
    BB = W[:, :, :-1] - lam[None, None, :] * W[:, :, -1:][:, :, [0]]
    Q = BB[:, :, keep] ** 2 / (lam_k * (1 - lam_k))[None, None, :]
    sup1.append(Q[:, 0, :].max(axis=1))
    sup2.append((Q[:, 0, :] + Q[:, 1, :]).max(axis=1))
sup1 = np.concatenate(sup1)
sup2 = np.concatenate(sup2)
q = lambda a, p: float(np.quantile(a, p))
R["andrews_supW_montecarlo"] = {
    "method": ("sup_{pi in [0.15,0.85]} BB_p(pi)'BB_p(pi)/(pi(1-pi)); Brownian "
               "bridge on 2000-point grid; 100,000 reps; seed 20260610"),
    "p1_supW_cv": {"90": round(q(sup1, .90), 2), "95": round(q(sup1, .95), 2),
                   "99": round(q(sup1, .99), 2)},
    "p1_validation_anchor": ("published Andrews (1993) Table I p=1 pi0=0.15 5pct "
                             "sup-F cv = 8.85 (Zivot 2003 lecture notes, Sec 4.2)"),
    "p2_supW_cv": {"90": round(q(sup2, .90), 2), "95": round(q(sup2, .95), 2),
                   "99": round(q(sup2, .99), 2)},
    "p2_supF_cv_Fform": {"90": round(q(sup2, .90) / 2, 2),
                         "95": round(q(sup2, .95) / 2, 2),
                         "99": round(q(sup2, .99) / 2, 2)},
    "note": ("F form for p=2: sup-F = sup-W / 2. Compare classical sup-F path "
             "max against p2_supF_cv_Fform; asymptotic CVs assume homoskedastic "
             "errors for the classical statistic."),
}

R["supf_meta"] = {
    "spec": ("USDC post-event +0..+72h N=73; depeg_pct ~ t + post_b + t_b; "
             "candidate break hours 11..61 (15 pct trim of t/72); classical Chow "
             "F df (2,69) and HAC Newey-West maxlag 5 joint Wald F df (2,69); "
             "panel-clean per clii_hac_extensions.py"),
}

# ---------------------------------------------------------------- Part 2
mv = pd.read_csv(MINUTE)
mv["minute"] = pd.to_datetime(mv["minute"].str.replace(" UTC", "", regex=False))
mv = mv.sort_values("minute").reset_index(drop=True)
mv["depeg_pct"] = (mv["vwap_usd"] - 1.0) * 100

s = mv.set_index("minute")["depeg_pct"]
t0, t1 = s.index.min(), s.index.max()
H6 = pd.Timedelta(hours=6)


def contrast(ts):
    pre = s[(s.index >= ts - H6) & (s.index < ts)]
    post = s[(s.index >= ts) & (s.index < ts + H6)]
    if len(pre) < 300 or len(post) < 300:  # require near-full 6h buffers
        return np.nan
    return post.mean() - pre.mean()


actual = contrast(FDIC)            # of-record anchor (2.81pp)
actual_2215 = contrast(ANNOUNCE_MIN)
feasible = s.index[(s.index >= t0 + H6) & (s.index <= t1 - H6 + pd.Timedelta(minutes=1))]
con = pd.Series({ts: contrast(ts) for ts in feasible}).dropna()


def episodes(idx):
    """Cluster sorted minutes into contiguous episodes (gap > 5 min breaks)."""
    if len(idx) == 0:
        return []
    idx = sorted(idx)
    eps, start, prev = [], idx[0], idx[0]
    for ts in idx[1:]:
        if (ts - prev) > pd.Timedelta(minutes=5):
            eps.append((start, prev))
            start = ts
        prev = ts
    eps.append((start, prev))
    return eps


def summarize(anchor, act):
    n_ge = int((con >= act).sum())
    rank = int((con > con.loc[anchor]).sum()) + 1 if anchor in con.index else None
    eps = episodes(list(con[con >= act].index))
    return {
        "anchor": str(anchor),
        "actual_contrast_pp": round(float(act), 4),
        "n_feasible_placebo_minutes": int(len(con)),
        "n_contrast_ge_actual": n_ge,
        "randomization_p": round(n_ge / len(con), 4),
        "rank_of_anchor_minute": rank,
        "n_contiguous_episodes_ge_actual": len(eps),
        "episodes_ge_actual": [[str(a), str(b)] for a, b in eps],
    }


top5 = con.sort_values(ascending=False).head(5)
R["minute_randomization"] = {
    "spec": ("usdc_minute_vwap.csv; depeg_pct = (vwap-1)*100; contrast(ts) = "
             "mean(depeg, [ts, ts+6h)) - mean(depeg, [ts-6h, ts)); feasible "
             "placebo minutes require full 6h buffers (>=300 obs each side) "
             f"inside {t0}..{t1}; p = share of feasible minutes with contrast "
             ">= actual; episodes cluster qualifying minutes with gap > 5 min"),
    "of_record_anchor_2200": summarize(FDIC, actual),
    "sensitivity_anchor_2215": summarize(ANNOUNCE_MIN, actual_2215),
    "top5_minutes": [{"minute": str(k), "contrast_pp": round(float(v), 4)}
                     for k, v in top5.items()],
}

# ---------------------------------------------------------------- Part 3
# Added 2026-12-17 for v3.8 (row S2:005:3 of the OpenAI reads take-in). The backstop's 22:00 bin and the six
# hours after it also hold the Federal Reserve's funding program, released with the joint statement, and the
# PSM's reopening, when MakerDAO's automatic module next raised the PSM's DAI ceiling. The reopening time is read
# from dai_psm_svb_state.json (the first autoline increase after the announcement minute), not typed here. This
# part is descriptive: it reports the minute path between the announcement and the reopening, with no test.
# Written with: Claude Code pid 217603 (claude-opus-5-5, linux192).
_psm = json.load(open(Path(__file__).resolve().parent / "dai_psm_svb_state.json"))
_inc = sorted({pd.Timestamp(h["autoline_last_increase_utc"]).tz_convert(None)
               for h in _psm["hourly"] if h.get("autoline_last_increase_utc")})
REOPEN = next(t for t in _inc if t > ANNOUNCE_MIN)
REOPEN_MIN = REOPEN.floor("min")
POST_END = ANNOUNCE_MIN + H6                     # 04:15 UTC March 13, the end of the six hours after 22:15
HOURLY_POST_END = FDIC + H6                      # 04:00 UTC March 13, the end of the six-hour bin window
M10 = pd.Timedelta(minutes=10)
M15 = pd.Timedelta(minutes=15)


def _mean(a, b):
    x = s[(s.index >= a) & (s.index < b)]
    return float(x.mean()), int(len(x))


def _level(a, b):
    m, n = _mean(a, b)
    return {"from_utc": str(a), "to_utc_exclusive": str(b), "mean_depeg_pp": round(m, 4), "n_minutes": n}


def _trailing10(t):
    """Mean depeg over the ten minutes ending at minute t (inclusive)."""
    return _mean(t - M10 + pd.Timedelta(minutes=1), t + pd.Timedelta(minutes=1))[0]


pre_hour = _mean(ANNOUNCE_MIN - pd.Timedelta(hours=1), ANNOUNCE_MIN)[0]
before_reopen_10 = _trailing10(REOPEN_MIN - pd.Timedelta(minutes=1))
at_hourly_end_10 = _trailing10(HOURLY_POST_END)
last15 = _mean(REOPEN_MIN - M15, REOPEN_MIN)[0]
after_reopen = _mean(REOPEN_MIN, POST_END)[0]
R["minute_path_backstop_to_psm_reopening"] = {
    "spec": ("usdc_minute_vwap.csv, depeg_pct = (vwap-1)*100; announcement minute 22:15 UTC March 12; PSM "
             "reopening = first autoline increase after it in dai_psm_svb_state.json; trailing ten-minute means "
             "end at the named minute; descriptive, no test"),
    "psm_reopening_utc": str(REOPEN),
    "psm_reopening_minute_utc": str(REOPEN_MIN),
    "minutes_announcement_to_reopening": int((REOPEN_MIN - ANNOUNCE_MIN) / pd.Timedelta(minutes=1)),
    "levels": {
        "six_hours_before_announcement": _level(ANNOUNCE_MIN - H6, ANNOUNCE_MIN),
        "hour_before_announcement": _level(ANNOUNCE_MIN - pd.Timedelta(hours=1), ANNOUNCE_MIN),
        "announcement_to_reopening": _level(ANNOUNCE_MIN, REOPEN_MIN),
        "last_15_minutes_before_reopening": _level(REOPEN_MIN - M15, REOPEN_MIN),
        "first_15_minutes_after_reopening": _level(REOPEN_MIN, REOPEN_MIN + M15),
        "reopening_to_six_hours_after_announcement": _level(REOPEN_MIN, POST_END),
        "six_hours_after_announcement": _level(ANNOUNCE_MIN, POST_END),
    },
    "trailing_10_minute_mean_pp": {
        str(t): round(_trailing10(t), 4) for t in [
            ANNOUNCE_MIN - pd.Timedelta(minutes=1), ANNOUNCE_MIN + M15, ANNOUNCE_MIN + 2 * M15,
            ANNOUNCE_MIN + 3 * M15, ANNOUNCE_MIN + 4 * M15, REOPEN_MIN - pd.Timedelta(minutes=1),
            REOPEN_MIN + M15, HOURLY_POST_END]},
    "share_of_rise_before_reopening": {
        "trailing_10_minute_form": round((before_reopen_10 - pre_hour) / (at_hourly_end_10 - pre_hour), 4),
        "trailing_10_minute_form_definition": (
            "(trailing ten-minute mean at the minute before the reopening minus the mean of the hour before the "
            "announcement) over (trailing ten-minute mean at 04:00 UTC March 13, the end of the six-hour bin "
            "window, minus the same pre-announcement mean)"),
        "window_mean_form": round((last15 - pre_hour) / (after_reopen - pre_hour), 4),
        "window_mean_form_definition": (
            "(mean of the 15 minutes before the reopening minus the mean of the hour before the announcement) over "
            "(mean from the reopening to 04:15 UTC March 13 minus the same pre-announcement mean)"),
    },
}

json.dump(R, open(OUT, "w"), indent=1, default=str)
print(json.dumps({k: v for k, v in R.items() if k != "f_path"}, indent=1, default=str))
print(f"f_path: {len(rows)} candidate break hours written to JSON")
