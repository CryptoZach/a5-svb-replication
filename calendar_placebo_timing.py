"""Controlled calendar-placebo timing tests for A5.

The cross-sectional design has one directly treated token, so its attainable
permutation p-value cannot cross conventional thresholds. This script instead
tests two externally timed, directional mechanism predictions in the time
dimension:

1. The USDC-USDT spread widens after Circle quantifies its SVB exposure.
2. The spread narrows after the FDIC backstop announcement.

For each anchor, the primary statistic is the change in the mean spread across
the six hours before and after the hourly bin containing the announcement.
Inference ranks that absolute change against the same statistic at every
available date at the same UTC hour in the 60-day panel. Matching on UTC hour
holds the intraday liquidity cycle fixed. The observed date is included in the
placebo set, so the attainable floor is 1/N.

This is a calendar-placebo rank test, not randomized treatment assignment.
Its interpretation requires exchangeability of non-event dates after matching
on UTC hour. USDT also appreciated during the flight to quality, so the script
reports the same test on USDC alone as a control-free sensitivity check.

Since 2026-12-17 (v3.8) the output also carries descriptive blocks that change no
value above: the same-hour dates each test excludes and why
(reference_set_and_screen_sensitivity.excluded_anchor_dates), both tests with the
three screened USDC hours restored four ways (restored_screened_hours), weekend-only
and state-matched reference sets, and, under descriptive_additions.disclosure_23_50,
the 00:00 first-full-hour window and exact-minute contrasts around the 23:50
statement (read from data/usdc_minute_vwap.csv).
"""

from __future__ import annotations

import json
from pathlib import Path

import numpy as np
import pandas as pd


HERE = Path(__file__).resolve().parent
DATA = HERE / "data" / "svb_did_panel_hourly.csv"
OUT = HERE / "calendar_placebo_timing.json"

PRIMARY_WINDOW_HOURS = 6

EVENTS = {
    "circle_quantified_exposure": {
        "exact_time_utc": "2023-03-11 03:11:00",
        "bin_anchor_utc": "2023-03-11 03:00:00",
        "first_full_post_hour_utc": "2023-03-11 04:00:00",
        "predicted_direction": "negative",
    },
    "fdic_backstop": {
        "exact_time_utc": "2023-03-12 22:15:00",
        "bin_anchor_utc": "2023-03-12 22:00:00",
        "first_full_post_hour_utc": "2023-03-12 23:00:00",
        "predicted_direction": "positive",
    },
}

# Silvergate announced its wind-down at 16:30 EST (21:30 UTC) on March 8, 2023 (8-K accepted 16:30:27 EST), and SVB
# released its $1.8 billion after-tax loss at 16:06 EST (21:06 UTC) the same evening, so the 21:00 UTC bin carries
# both announcements (sources/svb_timeline_2023-03/). Through v3.6 the anchor was 2023-03-08 00:00 UTC, 21.5 hours
# before either; that value is kept below as a record, not as a test.
SILVERGATE_ANCHOR = pd.Timestamp("2023-03-08 21:00:00")
SILVERGATE_ANCHOR_V3_6 = pd.Timestamp("2023-03-08 00:00:00")


def load_series() -> pd.DataFrame:
    panel = pd.read_csv(DATA, parse_dates=["timestamp"])
    panel = panel[
        ~((panel["token"] == "USDC") & (panel["price"] < 0.80))
    ].copy()
    wide = (
        panel[panel["token"].isin(["USDC", "USDT"])]
        .pivot_table(
            index="timestamp",
            columns="token",
            values="depeg_pct",
            aggfunc="mean",
        )
        .dropna(subset=["USDC", "USDT"])
        .sort_index()
    )
    wide["usdc_usdt_spread"] = wide["USDC"] - wide["USDT"]
    return wide


def load_series_with_tusd() -> pd.DataFrame:
    """Pivot including TUSD for the descriptive exposure-resolution cross-check.

    Kept separate from load_series so the designated USDC-USDT family is computed
    by an unchanged code path. Rows missing a token are dropped per-series via
    .dropna() at the call site, so adding TUSD does not alter the USDC-USDT panel.
    """
    panel = pd.read_csv(DATA, parse_dates=["timestamp"])
    panel = panel[~((panel["token"] == "USDC") & (panel["price"] < 0.80))].copy()
    wide = (
        panel[panel["token"].isin(["USDC", "USDT", "TUSD"])]
        .pivot_table(
            index="timestamp",
            columns="token",
            values="depeg_pct",
            aggfunc="mean",
        )
        .sort_index()
    )
    wide["tusd_usdt_spread"] = wide["TUSD"] - wide["USDT"]
    return wide


def window_contrast(
    series: pd.Series,
    anchor: pd.Timestamp,
    hours: int,
) -> float:
    before = series.loc[
        (series.index >= anchor - pd.Timedelta(hours=hours))
        & (series.index < anchor)
    ]
    after = series.loc[
        (series.index >= anchor)
        & (series.index < anchor + pd.Timedelta(hours=hours))
    ]
    if len(before) != hours or len(after) != hours:
        return float("nan")
    return float(after.mean() - before.mean())


def same_hour_placebo_test(
    series: pd.Series,
    anchor: pd.Timestamp,
    hours: int,
) -> dict:
    observed = window_contrast(series, anchor, hours)
    candidates = pd.date_range(
        series.index.min().normalize() + pd.Timedelta(hours=anchor.hour),
        series.index.max().normalize() + pd.Timedelta(hours=anchor.hour),
        freq="24h",
    )
    placebo = pd.Series(
        {candidate: window_contrast(series, candidate, hours) for candidate in candidates},
        dtype=float,
    ).dropna()
    abs_rank = int((placebo.abs() > abs(observed) + 1e-12).sum() + 1)
    p_two_sided = float((placebo.abs() >= abs(observed) - 1e-12).mean())
    return {
        "anchor_utc": str(anchor),
        "window_hours_each_side": hours,
        "effect_pp": round(observed, 4),
        "abs_rank": abs_rank,
        "n_same_hour_dates": int(len(placebo)),
        "two_sided_rank_p": p_two_sided,
        "attainable_floor": 1 / len(placebo),
        "pre_mean_pp": round(
            float(
                series.loc[
                    (series.index >= anchor - pd.Timedelta(hours=hours))
                    & (series.index < anchor)
                ].mean()
            ),
            4,
        ),
        "post_mean_pp": round(
            float(
                series.loc[
                    (series.index >= anchor)
                    & (series.index < anchor + pd.Timedelta(hours=hours))
                ].mean()
            ),
            4,
        ),
    }


def holm_adjust(p_values: list[float]) -> list[float]:
    values = np.asarray(p_values, dtype=float)
    order = np.argsort(values)
    adjusted = np.empty_like(values)
    running = 0.0
    m = len(values)
    for rank, index in enumerate(order):
        candidate = min(1.0, (m - rank) * values[index])
        running = max(running, candidate)
        adjusted[index] = running
    return adjusted.tolist()


# ---------------------------------------------------------------------------------------------------------------
# Added 2026-12-17 for the v3.8 revision (rows S2:005:8, S1 single pr-a5-p1of1-astra-8, pr-a5-p1of1-astra-7,
# pr-a5-p1of1-sol-9 and S2:005:16 of the OpenAI reads take-in). Every block below is DESCRIPTIVE: none is a
# designated test, so the Holm family stays at the two primary tests, and none changes a value computed above.
#   excluded_anchor_dates       each same-hour date a test drops for an incomplete window, with the reason
#   restored_screened_hours     both six-hour tests with the panel's three screened USDC hours put back four ways
#   weekend_only_reference_set  the tests ranked among Saturday and Sunday dates only
#   state_matched_reference_set the backstop ranked among dates whose pre-window spread was in a depeg state
#   disclosure_23_50 additions  the 00:00 first-full-hour window and exact-minute contrasts around 23:50
# Written with: Claude Code pid 217603 (claude-opus-5-5, linux192).
# ---------------------------------------------------------------------------------------------------------------
PANEL_USDC_SCREEN = 0.80  # load_series: the panel's only price screen drops USDC rows priced below $0.80
STATE_DEPTH_PP = -1.0  # state-matched set: six-hour pre-window mean spread below -1 percentage point
FIRST_FULL_HOUR_23_50 = pd.Timestamp("2023-03-11 00:00:00")
MINUTE_DATA = HERE / "data" / "usdc_minute_vwap.csv"
WINDOWS = {"three_hour": 3, "six_hour": PRIMARY_WINDOW_HOURS, "twelve_hour": 12}


def candidate_anchors(series: pd.Series, anchor: pd.Timestamp) -> pd.DatetimeIndex:
    """The same-hour dates same_hour_placebo_test considers, in its order."""
    return pd.date_range(
        series.index.min().normalize() + pd.Timedelta(hours=anchor.hour),
        series.index.max().normalize() + pd.Timedelta(hours=anchor.hour),
        freq="24h",
    )


def brief(result: dict) -> dict:
    return {k: result[k] for k in ("effect_pp", "abs_rank", "n_same_hour_dates", "two_sided_rank_p")}


def subset_placebo_test(series: pd.Series, anchor: pd.Timestamp, hours: int, keep) -> dict:
    """same_hour_placebo_test over only the candidate dates keep() admits (the observed date is always kept);
    the rank and p rules are the same."""
    observed = window_contrast(series, anchor, hours)
    placebo = pd.Series(
        {c: window_contrast(series, c, hours) for c in candidate_anchors(series, anchor) if c == anchor or keep(c)},
        dtype=float,
    ).dropna()
    order = placebo.abs().sort_values(ascending=False, kind="mergesort").index
    return {
        "anchor_utc": str(anchor),
        "window_hours_each_side": hours,
        "effect_pp": round(observed, 4),
        "abs_rank": int((placebo.abs() > abs(observed) + 1e-12).sum() + 1),
        "n_dates": int(len(placebo)),
        "two_sided_rank_p": float((placebo.abs() >= abs(observed) - 1e-12).mean()),
        "attainable_floor": 1 / len(placebo),
        "dates_by_abs_change": [
            {"anchor_utc": str(c), "weekday": c.day_name(), "change_pp": round(float(placebo[c]), 4)} for c in order
        ],
    }


def excluded_anchor_dates(wide: pd.DataFrame, raw: pd.DataFrame) -> dict:
    """For each designated event and window, the same-hour dates whose pre or post window is incomplete in the
    joint USDC-USDT series, and why: an hour outside the panel, an hour the USDC screen removed, or an hour with
    no USDC or USDT trade. These are the dates behind the 58 and 57 (rather than 60) of Table 3."""
    series = wide["usdc_usdt_spread"].dropna()
    start, end = series.index.min(), series.index.max()
    price = {
        (r.timestamp, r.token): float(r.price)
        for r in raw[raw["token"].isin(["USDC", "USDT"])].itertuples(index=False)
    }
    out = {
        "panel_first_hour_utc": str(start),
        "panel_last_hour_utc": str(end),
        "rule": (
            "a date enters a test only when all of its pre and post hours are in the joint USDC-USDT series; "
            "the series drops USDC rows priced below $0.80 and hours missing either token"
        ),
    }
    for event_name, event in EVENTS.items():
        anchor = pd.Timestamp(event["bin_anchor_utc"])
        out[event_name] = {}
        for label, hours in WINDOWS.items():
            rows = []
            for c in candidate_anchors(series, anchor):
                if not np.isnan(window_contrast(series, c, hours)):
                    continue
                need = pd.date_range(c - pd.Timedelta(hours=hours), c + pd.Timedelta(hours=hours - 1), freq="h")
                missing = [t for t in need if t not in series.index]
                reasons = []
                n_out = sum(1 for t in missing if t < start or t > end)
                if n_out:
                    reasons.append("%d window hour(s) fall outside the panel (%s to %s)" % (n_out, start, end))
                for t in missing:
                    if t < start or t > end:
                        continue
                    for tok in ("USDC", "USDT"):
                        if (t, tok) not in price:
                            reasons.append("%s: no %s trade in the hour" % (t, tok))
                        elif tok == "USDC" and price[(t, tok)] < PANEL_USDC_SCREEN:
                            reasons.append(
                                "%s: USDC VWAP %.4f removed by the panel's USDC screen (below $0.80)"
                                % (t, price[(t, tok)])
                            )
                rows.append({"anchor_utc": str(c), "missing_hours": [str(t) for t in missing], "reasons": reasons})
            out[event_name][label] = {
                "n_candidate_dates": int(len(candidate_anchors(series, anchor))),
                "n_excluded": len(rows),
                "excluded": rows,
            }
    return out


def restored_screened_hours(wide: pd.DataFrame, raw: pd.DataFrame) -> dict:
    """The two designated tests with the three USDC hours the panel screen removes put back: at par, by time
    interpolation from the neighbouring hours, at USDT's depeg in the same hour, and as raw (impossible) prints."""
    usdc_raw = raw[raw["token"] == "USDC"]
    screened = sorted(usdc_raw.loc[usdc_raw["price"] < PANEL_USDC_SCREEN, "timestamp"])
    wide_all = (
        raw[raw["token"].isin(["USDC", "USDT"])]
        .pivot_table(index="timestamp", columns="token", values="depeg_pct", aggfunc="mean")
        .sort_index()
    )
    out = {
        "screened_usdc_hours": [
            {
                "hour_utc": str(t),
                "usdc_vwap": round(float(usdc_raw.loc[usdc_raw["timestamp"] == t, "price"].iloc[0]), 6),
                "usdc_depeg_pp": round(float(wide_all.loc[t, "USDC"]), 4),
                "usdt_depeg_pp": round(float(wide_all.loc[t, "USDT"]), 4),
            }
            for t in screened
        ],
        "variants": {},
    }
    for kind in ("screened_as_committed", "par", "linear_interpolation", "usdt_same_hour",
                 "raw_unscreened_impossible_prints"):
        w = wide_all.copy()
        usdc = w["USDC"].copy()
        if kind == "screened_as_committed":
            usdc.loc[screened] = np.nan
        elif kind == "par":
            usdc.loc[screened] = 0.0
        elif kind == "linear_interpolation":
            gap = usdc.copy()
            gap.loc[screened] = np.nan
            usdc.loc[screened] = gap.interpolate(method="time").loc[screened]
        elif kind == "usdt_same_hour":
            usdc.loc[screened] = w.loc[screened, "USDT"]
        w["USDC"] = usdc
        w = w.dropna(subset=["USDC", "USDT"])
        w["usdc_usdt_spread"] = w["USDC"] - w["USDT"]
        res = {}
        for series_label, col in (("usdc_usdt_spread", "usdc_usdt_spread"), ("usdc_only", "USDC")):
            series = w[col].dropna()
            block = {}
            for event_name, event in EVENTS.items():
                anchor = pd.Timestamp(event["bin_anchor_utc"])
                block[event_name] = {
                    label: brief(same_hour_placebo_test(series, anchor, hours)) for label, hours in WINDOWS.items()
                }
            six = [block[e]["six_hour"]["two_sided_rank_p"] for e in EVENTS]
            block["holm_adjusted_p_six_hour"] = dict(zip(EVENTS, [round(p, 6) for p in holm_adjust(six)]))
            res[series_label] = block
        out["variants"][kind] = res
    # Self-check: the screened variant must reproduce the designated tests exactly.
    committed = {
        name: same_hour_placebo_test(wide["usdc_usdt_spread"].dropna(), pd.Timestamp(e["bin_anchor_utc"]), 6)
        for name, e in EVENTS.items()
    }
    out["screened_as_committed_reproduces_primary"] = all(
        out["variants"]["screened_as_committed"]["usdc_usdt_spread"][name]["six_hour"] == brief(committed[name])
        for name in EVENTS
    )
    if not out["screened_as_committed_reproduces_primary"]:
        raise SystemExit("restored_screened_hours: the screened variant does not reproduce the primary tests")
    out["note"] = (
        "The three screened hours print USDC below $0.07 while the neighbouring hours trade within about 0.1 "
        "percent of par, so the raw variant keeps impossible prints and is shown only to document what the "
        "screen removes; par, interpolation and USDT's same-hour value are the plausible restorations."
    )
    return out


def reference_sets(wide: pd.DataFrame) -> tuple[dict, dict]:
    """Weekend-only sets for both tests, and a state-matched set for the backstop, whose pre window was in a
    depeg state; both pre-window means are written beside the sets."""
    weekend = {}
    for series_label, col in (("usdc_usdt_spread", "usdc_usdt_spread"), ("usdc_only", "USDC")):
        series = wide[col].dropna()
        weekend[series_label] = {
            name: subset_placebo_test(series, pd.Timestamp(e["bin_anchor_utc"]), PRIMARY_WINDOW_HOURS,
                                      lambda c: c.dayofweek >= 5)
            for name, e in EVENTS.items()
        }
    weekend["rule"] = (
        "candidate dates whose anchor hour falls on a Saturday or Sunday (UTC); the 60-day panel holds 17 "
        "weekend days, so a set cannot exceed 17 dates and its two-sided p cannot fall below 1/17"
    )
    spread = wide["usdc_usdt_spread"].dropna()

    def pre_mean(c: pd.Timestamp) -> float:
        x = spread[(spread.index >= c - pd.Timedelta(hours=PRIMARY_WINDOW_HOURS)) & (spread.index < c)]
        return float(x.mean()) if len(x) == PRIMARY_WINDOW_HOURS else float("nan")

    backstop = pd.Timestamp(EVENTS["fdic_backstop"]["bin_anchor_utc"])
    state = {
        "rule": (
            "candidate dates whose six-hour pre-window mean USDC-USDT spread is below %.1f percentage point, "
            "a depeg state like the backstop's own pre window" % STATE_DEPTH_PP
        ),
        "fdic_backstop_pre_window_mean_pp": round(pre_mean(backstop), 4),
        "fdic_backstop": subset_placebo_test(spread, backstop, PRIMARY_WINDOW_HOURS,
                                             lambda c: pre_mean(c) < STATE_DEPTH_PP),
        "not_computed_for_disclosure": (
            "the disclosure's pre window averaged %.4f percentage points, inside the ordinary range, so its "
            "state-matched set is the full same-hour set already reported"
            % pre_mean(pd.Timestamp(EVENTS["circle_quantified_exposure"]["bin_anchor_utc"]))
        ),
    }
    return weekend, state


def minute_contrasts_2350() -> dict:
    """Exact-minute USDC contrasts around Circle's 23:50 UTC March 10 statement, all ending before 03:11.
    usdc_minute_vwap.csv is USDC only (no USDT minute series), so these are levels and changes, not ranks."""
    mv = pd.read_csv(MINUTE_DATA)
    mv["minute"] = pd.to_datetime(mv["minute"].str.replace(" UTC", "", regex=False))
    s = mv.set_index("minute").sort_index()["vwap_usd"].sub(1.0).mul(100.0)
    t0 = pd.Timestamp("2023-03-10 23:50:00")

    def mean(a: pd.Timestamp, b: pd.Timestamp) -> tuple[float, int]:
        x = s[(s.index >= a) & (s.index < b)]
        return float(x.mean()), int(len(x))

    def level(a: pd.Timestamp, b: pd.Timestamp) -> dict:
        m, n = mean(a, b)
        return {"from_utc": str(a), "to_utc_exclusive": str(b), "mean_depeg_pp": round(m, 4), "n_minutes": n}

    def change(pre_h: float, post_end: pd.Timestamp) -> dict:
        a = t0 - pd.Timedelta(hours=pre_h)
        return {"pre": level(a, t0), "post": level(t0, post_end),
                "change_pp": round(mean(t0, post_end)[0] - mean(a, t0)[0], 4)}

    return {
        "statement_minute_utc": str(t0),
        "one_hour_each_side": change(1, t0 + pd.Timedelta(hours=1)),
        "three_hours_each_side": change(3, t0 + pd.Timedelta(hours=3)),
        "three_hours_before_to_disclosure": change(3, pd.Timestamp("2023-03-11 03:11:00")),
        "half_hour_before": level(t0 - pd.Timedelta(minutes=30), t0),
        "half_hour_after": level(t0, t0 + pd.Timedelta(minutes=30)),
        "source": "data/usdc_minute_vwap.csv, depeg_pp = (vwap_usd - 1) x 100",
    }


def event_results(wide: pd.DataFrame, series_name: str) -> dict:
    series = wide[series_name].dropna()
    primary = {}
    sensitivity = {}
    for event_name, event in EVENTS.items():
        bin_anchor = pd.Timestamp(event["bin_anchor_utc"])
        full_hour_anchor = pd.Timestamp(event["first_full_post_hour_utc"])
        primary[event_name] = same_hour_placebo_test(
            series, bin_anchor, PRIMARY_WINDOW_HOURS
        )
        sensitivity[event_name] = {
            "three_hour": same_hour_placebo_test(series, bin_anchor, 3),
            "twelve_hour": same_hour_placebo_test(series, bin_anchor, 12),
            "first_full_post_hour_six_hour": same_hour_placebo_test(
                series, full_hour_anchor, PRIMARY_WINDOW_HOURS
            ),
        }
    raw_p = [primary[name]["two_sided_rank_p"] for name in EVENTS]
    adjusted = holm_adjust(raw_p)
    for event_name, adjusted_p in zip(EVENTS, adjusted):
        primary[event_name]["holm_adjusted_p_two_tests"] = round(adjusted_p, 6)
        primary[event_name]["predicted_direction"] = EVENTS[event_name][
            "predicted_direction"
        ]
    return {"primary": primary, "sensitivity": sensitivity}


def main() -> None:
    wide = load_series()
    raw = pd.read_csv(DATA, parse_dates=["timestamp"])
    weekend_sets, state_set = reference_sets(wide)
    spread = event_results(wide, "usdc_usdt_spread")
    usdc_only = event_results(wide, "USDC")
    silvergate = same_hour_placebo_test(
        wide["usdc_usdt_spread"].dropna(),
        SILVERGATE_ANCHOR,
        PRIMARY_WINDOW_HOURS,
    )
    circle_primary = spread["primary"]["circle_quantified_exposure"]
    fdic_primary = spread["primary"]["fdic_backstop"]

    # Descriptive additions (NOT designated tests; the Holm family stays at two).
    # 1) Circle's 23:50 UTC March 10 statement named SVB among six reserve banks
    #    WITHOUT an amount. Its six-hour post window overlaps the 03:11 quantified
    #    disclosure, so this is the information-quantification margin: context, not
    #    clean identification.
    anchor_23_50 = pd.Timestamp("2023-03-10 23:00:00")
    disclosure_23_50 = {
        "note": (
            "Circle's 23:50 UTC March 10 statement named SVB among six reserve banks "
            "without an amount; DESCRIPTIVE context only, not a third designated test. "
            "The six-hour post window overlaps the 03:11 quantified disclosure."
        ),
        "three_hour_clean_note": (
            "A three-hour window at the same 23:00 bin ends at 02:00 UTC, before the "
            "03:11 quantified disclosure, so it is clean of that overlap. It opens at "
            "23:00, 50 minutes before the statement and during the decline that began "
            "at onset near 21:00, so it records a bin-level association, not an "
            "immediate response to the qualitative naming; the exact-minute contrasts "
            "around 23:50 are in usdc_minute_exact_2350. PRE-REGISTERED disposition "
            "(decided before observing the number): abs rank 3 or worse continues with a "
            "descriptive modest-response clause; abs rank 1 or 2 pauses before the freeze."
        ),
        "exact_time_utc": "2023-03-10 23:50:00",
        "bin_anchor_utc": "2023-03-10 23:00:00",
        "usdc_usdt_spread": same_hour_placebo_test(
            wide["usdc_usdt_spread"].dropna(), anchor_23_50, PRIMARY_WINDOW_HOURS
        ),
        "usdc_only": same_hour_placebo_test(
            wide["USDC"].dropna(), anchor_23_50, PRIMARY_WINDOW_HOURS
        ),
        "usdc_usdt_spread_three_hour_clean": same_hour_placebo_test(
            wide["usdc_usdt_spread"].dropna(), anchor_23_50, 3
        ),
        "usdc_only_three_hour_clean": same_hour_placebo_test(
            wide["USDC"].dropna(), anchor_23_50, 3
        ),
        # Added 2026-12-17 (rows S1 single pr-a5-p1of1-sol-9 and S2:005:16): the first full hour after the
        # statement, and exact-minute contrasts from the minute series. Descriptive, like the rest of this block.
        "first_full_hour_note": (
            "The first full hour after the 23:50 statement starts at 00:00 UTC on March 11. "
            "A three-hour window there (pre 21:00 to 23:59, post 00:00 to 02:59) ends before "
            "the 03:11 disclosure and leaves the 23:00 hour, which holds the 50 minutes "
            "before the statement, in the pre window."
        ),
        "first_full_hour_utc": "2023-03-11 00:00:00",
        "usdc_usdt_spread_first_full_hour_three_hour": same_hour_placebo_test(
            wide["usdc_usdt_spread"].dropna(), FIRST_FULL_HOUR_23_50, 3
        ),
        "usdc_only_first_full_hour_three_hour": same_hour_placebo_test(
            wide["USDC"].dropna(), FIRST_FULL_HOUR_23_50, 3
        ),
        "usdc_minute_exact_2350": minute_contrasts_2350(),
    }
    # 2) TUSD held about $800M at Signature (about 40 percent of bank balances);
    #    the 22:15 backstop resolved BOTH SVB and Signature. Two-sided prediction:
    #    exposure resolution could lift TUSD, or deflate its flight-to-quality premium.
    wide_tusd = load_series_with_tusd()
    anchor_backstop = pd.Timestamp("2023-03-12 22:00:00")
    tusd_exposure_resolution = {
        "note": (
            "TUSD held about $800M at Signature (about 40 percent of bank balances); "
            "the 22:15 backstop resolved both SVB and Signature. Two-sided prediction. "
            "DESCRIPTIVE; TUSD coverage is sparse so the same-hour placebo set is small."
        ),
        "bin_anchor_utc": "2023-03-12 22:00:00",
        "tusd_only": same_hour_placebo_test(
            wide_tusd["TUSD"].dropna(), anchor_backstop, PRIMARY_WINDOW_HOURS
        ),
        "tusd_minus_usdt": same_hour_placebo_test(
            wide_tusd["tusd_usdt_spread"].dropna(), anchor_backstop, PRIMARY_WINDOW_HOURS
        ),
    }
    halt3_watch = {
        "disclosure_23_50_spread_abs_rank": disclosure_23_50["usdc_usdt_spread"]["abs_rank"],
        "disclosure_23_50_rivals_0311_rank_le_2": (
            disclosure_23_50["usdc_usdt_spread"]["abs_rank"] <= 2
        ),
        "disclosure_23_50_three_hour_clean_spread_abs_rank": (
            disclosure_23_50["usdc_usdt_spread_three_hour_clean"]["abs_rank"]
        ),
        "disclosure_23_50_three_hour_clean_spread_n_dates": (
            disclosure_23_50["usdc_usdt_spread_three_hour_clean"]["n_same_hour_dates"]
        ),
        "disclosure_23_50_three_hour_clean_rank_le_2": (
            disclosure_23_50["usdc_usdt_spread_three_hour_clean"]["abs_rank"] <= 2
        ),
        "disclosure_23_50_three_hour_clean_usdc_only_abs_rank": (
            disclosure_23_50["usdc_only_three_hour_clean"]["abs_rank"]
        ),
        "disclosure_23_50_three_hour_clean_usdc_only_n_dates": (
            disclosure_23_50["usdc_only_three_hour_clean"]["n_same_hour_dates"]
        ),
        "tusd_only_abs_rank": tusd_exposure_resolution["tusd_only"]["abs_rank"],
        "tusd_only_n_dates": tusd_exposure_resolution["tusd_only"]["n_same_hour_dates"],
        "tusd_minus_usdt_abs_rank": tusd_exposure_resolution["tusd_minus_usdt"]["abs_rank"],
        "tusd_minus_usdt_n_dates": tusd_exposure_resolution["tusd_minus_usdt"]["n_same_hour_dates"],
    }

    gates = {
        "circle_spread_effect_negative": (
            circle_primary["effect_pp"] < 0
        ),
        "fdic_spread_effect_positive": (
            fdic_primary["effect_pp"] > 0
        ),
        "both_primary_spread_ranks_equal_one": all(
            result["abs_rank"] == 1 for result in spread["primary"].values()
        ),
        "both_primary_holm_p_below_0_05": all(
            result["holm_adjusted_p_two_tests"] < 0.05
            for result in spread["primary"].values()
        ),
        "usdc_only_primary_ranks_equal_one": all(
            result["abs_rank"] == 1 for result in usdc_only["primary"].values()
        ),
        "spread_anchor_and_bandwidth_sensitivity_p_at_most_0_05": all(
            result["two_sided_rank_p"] <= 0.05
            for event in spread["sensitivity"].values()
            for result in event.values()
        ),
        "silvergate_not_extreme": silvergate["two_sided_rank_p"] > 0.10,
        "manuscript_anchor_values_match": (
            abs(circle_primary["effect_pp"] - (-6.2523)) < 0.0001
            and circle_primary["abs_rank"] == 1
            and circle_primary["n_same_hour_dates"] == 58
            and abs(fdic_primary["effect_pp"] - 3.0088) < 0.0001
            and fdic_primary["abs_rank"] == 1
            and fdic_primary["n_same_hour_dates"] == 57
            and all(
                abs(result["holm_adjusted_p_two_tests"] - 0.034483) < 0.000002
                for result in spread["primary"].values()
            )
        ),
    }
    gates["ALL_PASS"] = all(gates.values())

    output = {
        "method": {
            "outcome_primary": "USDC depeg percentage minus USDT depeg percentage",
            "statistic": (
                "mean outcome in the six hours after the anchor minus mean outcome "
                "in the six hours before the anchor"
            ),
            "placebo_set": (
                "all available dates in the 60-day panel at the same UTC hour, "
                "requiring complete pre and post windows"
            ),
            "p_value": (
                "two-sided absolute-rank p, with the observed date included; "
                "Holm adjustment across the two primary timing hypotheses"
            ),
            "interpretation_limit": (
                "the analysis is retrospective and not preregistered; calendar-placebo "
                "inference requires date exchangeability after same-hour matching and "
                "does not create randomized treatment assignment"
            ),
        },
        "panel": {
            "start": str(wide.index.min()),
            "end": str(wide.index.max()),
            "joint_usdc_usdt_hours": int(len(wide)),
        },
        "usdc_usdt_spread": spread,
        "usdc_only_sensitivity": usdc_only,
        "silvergate_placebo": silvergate,
        "silvergate_placebo_usdc_only": same_hour_placebo_test(
            wide["USDC"].dropna(), SILVERGATE_ANCHOR, PRIMARY_WINDOW_HOURS),
        "silvergate_placebo_v3_6_anchor_before_the_announcement": same_hour_placebo_test(
            wide["usdc_usdt_spread"].dropna(), SILVERGATE_ANCHOR_V3_6, PRIMARY_WINDOW_HOURS),
        "descriptive_additions": {
            "disclosure_23_50": disclosure_23_50,
            "tusd_exposure_resolution": tusd_exposure_resolution,
        },
        "halt3_watch": halt3_watch,
        "acceptance_gates": gates,
        "reference_set_and_screen_sensitivity": {
            "note": (
                "Added 2026-12-17 for v3.8. Descriptive: no block here is a designated test, the Holm family "
                "stays at the two primary tests, and no value above changes."
            ),
            "excluded_anchor_dates": excluded_anchor_dates(wide, raw),
            "restored_screened_hours": restored_screened_hours(wide, raw),
            "weekend_only_reference_set": weekend_sets,
            "state_matched_reference_set": state_set,
        },
    }

    OUT.write_text(json.dumps(output, indent=2) + "\n", encoding="utf-8")
    print(json.dumps(output, indent=2))
    if not gates["ALL_PASS"]:
        raise SystemExit("calendar-placebo timing acceptance gate failed")


if __name__ == "__main__":
    main()
