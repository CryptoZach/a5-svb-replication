"""A5 DEX price validation (added 2026-12-17, v3.8): what the panel's prices measure, and how the paper's headline
timing and price values compare when trades are priced from their other leg.

Why. The two OpenAI reads (rows S1 pair pr-a5-p1of1-astra-6 and S2:005:20 of the take-in) asked how each trade gets
its dollar value and asked for the trough and the announcement-window changes to be validated with independently
priced quote legs. The committed VWAP is SUM(amount_usd) / SUM(token_bought_amount) over Dune `dex.trades` buys of the
stablecoin (sql/TS-SVB-01_6929860.sql), so its value rests on how Dune sets `amount_usd`.

Inputs (pulled 2026-12-17 from Dune by the SQL in sql/dune_validation_2026-12-17/; a data-vintage note is in
data/dune_validation_2026-12-17/README.md), all read from data/:
  dune_validation_2026-12-17/valuation_leg_by_token_day.csv   per token and UTC day: trades and amount_usd where
      amount_usd equals the bought amount times Dune's price for the bought token only, the sold amount times Dune's
      price for the sold token only, both (within 0.1 percent), or neither
  dune_validation_2026-12-17/hourly_independent_legs.csv      per hour and token (USDC, USDT; 2023-02-15 to 2023-04-15):
      vwap_majors_sold_leg = SUM(sold amount x Dune's minute price of the sold token) / SUM(bought amount) over buys
      whose sold token is WETH, WBTC, wstETH or stETH, with maj_n trades; vwap_majors_bought_leg_same_trades, the
      committed valuation on those same trades; ns_median_ratio, the median over every trade with a priced sold leg
      outside the ten panel tokens of (sold amount x sold price / bought amount), with ns_n_priced trades
  dune_validation_2026-12-17/minute_independent_legs.csv      the same measures per minute for USDC, March 10 to 13
  dune_validation_2026-12-17/minute_usdt_at_par.csv            per minute for USDC, March 10 to 13: the committed
      valuation re-pulled and the price of USDC bought with USDT valued at $1 per USDT, with counts
  dune_validation_2026-12-17/venue_shares.csv                 buy volume (amount_usd) by venue and token
  dune_validation_2026-12-17/coverage_by_day.csv              per token and UTC day: the share of buy trades and of buy
      volume whose sold token is outside the ten panel tokens (all, and those with a Dune price), and whose sold
      token is USDT
  svb_did_panel_hourly.csv, usdc_minute_vwap.csv               the committed series
Rules, fixed before the full-window series were read (2026-12-17):
  1. An hour (or minute) enters an independent series only when its measure rests on at least MIN_TRADES = 5 trades;
     a variant with no minimum is reported beside it.
  2. The panel's USDC screen (price below $0.80 dropped) applies to every series, as in calendar_placebo_timing.py.
  3. The within-USDC event-path value at hour k is depeg(k) - depeg(-1), hour 0 = 2023-03-10 21:00 UTC (Appendix A.1);
     the six-hour changes and their same-hour ranks are calendar_placebo_timing.py's own functions applied to each
     series (USDC-minus-USDT spread and USDC alone, both tokens valued the same way).
  4. The committed series must reproduce the printed values (-9.77, -6.25, +3.01, ranks 1 of 58 and 57), or the
     script stops.
Writes dex_price_validation.json. Run from data/ like the other scripts, or from replication/.
Written with: Claude Code pid 217603 (claude-opus-5-5, linux192).
"""
from __future__ import annotations

import csv
import json
import sys
from pathlib import Path

import numpy as np
import pandas as pd

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import calendar_placebo_timing as cpt  # noqa: E402  (the designated tests' own functions)

DATA = HERE / "data"
VAL = DATA / "dune_validation_2026-12-17"
OUT = HERE / "dex_price_validation.json"
MIN_TRADES = 5
ONSET = pd.Timestamp("2023-03-10 21:00:00")
DISCLOSURE = pd.Timestamp(cpt.EVENTS["circle_quantified_exposure"]["bin_anchor_utc"])
BACKSTOP = pd.Timestamp(cpt.EVENTS["fdic_backstop"]["bin_anchor_utc"])
STRESS_DAYS = ("2023-03-10", "2023-03-11", "2023-03-12", "2023-03-13")


def ts(s: str) -> pd.Timestamp:
    return pd.Timestamp(str(s).replace(" UTC", "")[:19])


def committed_hourly() -> pd.DataFrame:
    p = pd.read_csv(DATA / "svb_did_panel_hourly.csv", parse_dates=["timestamp"])
    p = p[p["token"].isin(["USDC", "USDT"])]
    p = p[~((p["token"] == "USDC") & (p["price"] < 0.80))]
    return p.pivot_table(index="timestamp", columns="token", values="price", aggfunc="mean").sort_index()


def independent_hourly(price_col: str, count_col: str, min_trades: int) -> pd.DataFrame:
    h = pd.read_csv(VAL / "hourly_independent_legs.csv")
    h["timestamp"] = h["hour"].map(ts)
    h = h[pd.to_numeric(h[count_col], errors="coerce").fillna(0) >= min_trades]
    w = h.pivot_table(index="timestamp", columns="tok", values=price_col, aggfunc="mean").sort_index()
    if "USDC" in w:
        w.loc[w["USDC"] < 0.80, "USDC"] = np.nan
    return w


def tests(prices: pd.DataFrame) -> dict:
    """The designated timing tests and the event path on one series (prices -> depeg percent)."""
    dep = (prices - 1.0) * 100.0
    wide = dep[["USDC", "USDT"]].dropna()
    wide["usdc_usdt_spread"] = wide["USDC"] - wide["USDT"]
    out = {"joint_hours": int(len(wide))}
    for series_label, col in (("usdc_usdt_spread", "usdc_usdt_spread"), ("usdc_only", "USDC")):
        s = wide[col].dropna()
        res = {}
        for name, anchor in (("circle_quantified_exposure", DISCLOSURE), ("fdic_backstop", BACKSTOP)):
            r = cpt.same_hour_placebo_test(s, anchor, cpt.PRIMARY_WINDOW_HOURS)
            res[name] = {k: r[k] for k in ("effect_pp", "abs_rank", "n_same_hour_dates", "two_sided_rank_p")}
        p = [res[n]["two_sided_rank_p"] for n in ("circle_quantified_exposure", "fdic_backstop")]
        h = cpt.holm_adjust(p)
        res["holm_adjusted_p"] = {"circle_quantified_exposure": round(h[0], 6), "fdic_backstop": round(h[1], 6)}
        out[series_label] = res
    u = dep["USDC"].dropna()
    ref = u.get(ONSET - pd.Timedelta(hours=1))
    path = {k: float(u[ONSET + pd.Timedelta(hours=k)] - ref) for k in range(0, 73)
            if ONSET + pd.Timedelta(hours=k) in u.index and ref is not None and not np.isnan(ref)}
    if path:
        kmin = min(path, key=path.get)
        out["event_path"] = {"hour_minus_1_depeg_pp": round(float(ref), 4),
                             "value_at_plus_10_pp": round(path[10], 4) if 10 in path else None,
                             "minimum_pp": round(path[kmin], 4), "minimum_hour": int(kmin),
                             "hours_with_values": len(path)}
    stress = prices["USDC"][(prices.index >= pd.Timestamp("2023-03-10")) & (prices.index < pd.Timestamp("2023-03-14"))].dropna()
    if len(stress):
        out["usdc_hourly_low_mar10_13"] = {"price": round(float(stress.min()), 5), "hour_utc": str(stress.idxmin())}
    return out


def valuation_legs() -> dict:
    v = pd.read_csv(VAL / "valuation_leg_by_token_day.csv")
    v["day"] = v["day"].astype(str).str[:10]
    out = {}
    for tok in ("USDC", "USDT", "DAI"):
        d = v[(v["tok"] == tok) & (v["day"].isin(STRESS_DAYS))]
        n = {k: float(d["diag_%s_n" % k].sum()) for k in ("bought_only", "sold_only", "both", "neither")}
        usd = {k: float(pd.to_numeric(d["diag_%s_usd" % k], errors="coerce").fillna(0).sum())
               for k in ("bought_only", "sold_only", "both", "neither")}
        tn, tu = sum(n.values()), sum(usd.values())
        out[tok] = {"trades_priced_both_legs": int(tn),
                    "share_of_trades": {k: round(n[k] / tn, 4) for k in n},
                    "share_of_amount_usd": {k: round(usd[k] / tu, 4) for k in usd}}
    out["period"] = "UTC days 2023-03-10 to 2023-03-13, trades whose bought and sold tokens both have a Dune minute price"
    return out


def minute_lows() -> dict:
    out = {}
    mv = pd.read_csv(DATA / "usdc_minute_vwap.csv")
    i = mv["vwap_usd"].idxmin()
    out["committed"] = {"price": round(float(mv.loc[i, "vwap_usd"]), 6), "minute_utc": str(mv.loc[i, "minute"])[:16],
                        "trades": int(mv.loc[i, "trade_count"])}

    def low(df, pcol, ncol, nmin):
        d = df[pd.to_numeric(df[ncol], errors="coerce").fillna(0) >= nmin].copy()
        d[pcol] = pd.to_numeric(d[pcol], errors="coerce")
        d = d.dropna(subset=[pcol])
        if not len(d):
            return None
        j = d[pcol].idxmin()
        return {"price": round(float(d.loc[j, pcol]), 6), "minute_utc": str(d.loc[j, "minute"])[:16],
                "trades": int(float(d.loc[j, ncol]))}

    ind = pd.read_csv(VAL / "minute_independent_legs.csv")
    par = pd.read_csv(VAL / "minute_usdt_at_par.csv")
    for nmin in (MIN_TRADES, 10):
        out["at_least_%d_trades" % nmin] = {
            "majors_sold_leg": low(ind, "vwap_majors_sold_leg", "maj_n", nmin),
            "median_ratio": low(ind, "ns_median_ratio", "ns_n_priced", nmin),
            "usdt_sold_at_par": low(par, "vwap_usdt_at_par", "usdt_n", nmin),
        }
    return out


def venues() -> dict:
    v = pd.read_csv(VAL / "venue_shares.csv")
    out = {}
    for col, label in (("w_usd", "whole_window"), ("s_usd", "mar10_13")):
        d = v[v["tok"].isin(["USDC", "USDT", "DAI"])].copy()
        d[col] = pd.to_numeric(d[col], errors="coerce").fillna(0)
        tot = d[col].sum()
        uni = d[(d["project"] == "uniswap") & (d["version"].astype(str) == "3")][col].sum()
        cur = d[d["project"] == "curve"][col].sum()
        out[label] = {"uniswap_v3_share": round(uni / tot, 4), "curve_share": round(cur / tot, 4),
                      "uniswap_v3_plus_curve_share": round((uni + cur) / tot, 4), "buy_volume_usd": round(tot, 0)}
    out["scope"] = "USDC, USDT and DAI buys pooled, amount_usd; mar10_13 is 2023-03-10 00:00 to 2023-03-14 00:00 UTC"
    return out


def coverage() -> dict:
    """How much buy volume the trade-implied median rests on: trades whose sold token is outside the panel and has a
    Dune minute price (ns_priced_volume_share), by token, for each stress day."""
    c = pd.read_csv(VAL / "coverage_by_day.csv")
    c["day"] = c["day"].astype(str).str[:10]
    out = {"measure": "share of each token's buy volume (amount_usd) on trades whose sold token is outside the ten panel "
                      "tokens and has a Dune minute price; usdt_sold: the share whose sold token is USDT"}
    for tok in ("USDC", "USDT", "DAI"):
        d = c[(c["tok"] == tok) & (c["day"].isin(STRESS_DAYS))].set_index("day")
        out[tok] = {day: {"priced_non_panel_sold_leg": round(float(d.loc[day, "ns_priced_volume_share"]), 4),
                          "usdt_sold": round(float(d.loc[day, "usdt_volume_share"]), 4)} for day in d.index}
    u = [out["USDC"][d]["priced_non_panel_sold_leg"] for d in ("2023-03-11", "2023-03-12", "2023-03-13")]
    out["usdc_mar11_13_range"] = [min(u), max(u)]
    return out


def main() -> None:
    R = {"rules": {"min_trades": MIN_TRADES, "usdc_screen": "price below 0.80 dropped, every series",
                   "anchors_utc": [str(DISCLOSURE), str(BACKSTOP)], "onset_utc": str(ONSET)}}
    series = {
        "committed": committed_hourly(),
        "majors_sold_leg": independent_hourly("vwap_majors_sold_leg", "maj_n", MIN_TRADES),
        "median_ratio": independent_hourly("ns_median_ratio", "ns_n_priced", MIN_TRADES),
        "majors_bought_leg_same_trades": independent_hourly("vwap_majors_bought_leg_same_trades", "maj_n", MIN_TRADES),
        "majors_sold_leg_no_minimum": independent_hourly("vwap_majors_sold_leg", "maj_n", 1),
        "median_ratio_no_minimum": independent_hourly("ns_median_ratio", "ns_n_priced", 1),
    }
    R["series"] = {k: tests(v) for k, v in series.items()}
    c = R["series"]["committed"]
    checks = {
        "trough_minus_9_7674": abs(c["event_path"]["value_at_plus_10_pp"] - (-9.7674)) < 0.0005,
        "disclosure_minus_6_2523_rank_1_of_58": abs(c["usdc_usdt_spread"]["circle_quantified_exposure"]["effect_pp"]
                                                    - (-6.2523)) < 0.0005
        and c["usdc_usdt_spread"]["circle_quantified_exposure"]["abs_rank"] == 1
        and c["usdc_usdt_spread"]["circle_quantified_exposure"]["n_same_hour_dates"] == 58,
        "backstop_plus_3_0088_rank_1_of_57": abs(c["usdc_usdt_spread"]["fdic_backstop"]["effect_pp"] - 3.0088) < 0.0005
        and c["usdc_usdt_spread"]["fdic_backstop"]["abs_rank"] == 1
        and c["usdc_usdt_spread"]["fdic_backstop"]["n_same_hour_dates"] == 57,
    }
    R["committed_reproduces_printed"] = checks
    if not all(checks.values()):
        raise SystemExit("the committed series does not reproduce the printed values: %s" % checks)
    R["valuation_legs"] = valuation_legs()
    R["minute_lows"] = minute_lows()
    R["venues"] = venues()
    R["coverage"] = coverage()
    OUT.write_text(json.dumps(R, indent=1) + "\n", encoding="utf-8")
    print(json.dumps(R, indent=1))


if __name__ == "__main__":
    main()
