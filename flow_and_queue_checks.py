"""A5 flow and queue checks (added 2026-12-17, v3.8): the Curve 3pool's net flows split by event type, and the
redemption-queue and PSM senders counted on complete transfer logs.

Why. Rows S2:005:31 and S2:005:19 of the OpenAI reads take-in. Section 6.2 reports the 3pool's net absorption of USDC
and DAI and its USDT outflow from an hourly transfer extract that does not separate swaps from liquidity deposits and
withdrawals; Table 4 reports the senders into Circle's burn wallets and the PSM, with top-5 and top-10 shares whose
baseline was computed from a 500-address extract.

Inputs (pulled 2026-12-17 from Dune by the SQL in sql/dune_validation_2026-12-17/), read from data/:
  dune_validation_2026-12-17/curve_3pool_by_event_type.csv  every USDC, USDT and DAI transfer to or from the 3pool
      (0xbEbc44782C7dB0a1A60Cb6fe97d0b483032FF1c7) from 2023-03-10 00:00 to 2023-03-13 01:00 UTC, grouped by the
      pool events its transaction emits (TokenExchange; AddLiquidity; RemoveLiquidity, RemoveLiquidityOne,
      RemoveLiquidityImbalance), token units in and out
  dune_validation_2026-12-17/queue_senders_complete_logs.csv  USDC transfers into the three burn wallets of saved
      query 7691255 and into the two PSM addresses, transfers FROM the zero address (mints) excluded, by UTC day and
      for the periods March 3 to 6 (base) and March 10 to 13 (stress): distinct senders, value, top-5 and top-10
      values, and senders and value at or above $25,177, $100,000 and $1,000,000
  curve_3pool_hourly.csv  the committed extract, whose nets over the same window the split must reproduce
Writes flow_and_queue_checks.json. Run from data/ like the other scripts, or from replication/.
Written with: Claude Code pid 217603 (claude-opus-5-5, linux192).
"""
from __future__ import annotations

import json
from pathlib import Path

import pandas as pd

HERE = Path(__file__).resolve().parent
DATA = HERE / "data"
VAL = DATA / "dune_validation_2026-12-17"
OUT = HERE / "flow_and_queue_checks.json"
LO, HI = pd.Timestamp("2023-03-10 00:00:00"), pd.Timestamp("2023-03-13 01:00:00")


def truthy(x) -> bool:
    return str(x).strip().lower() in ("true", "1", "t")


def curve_split() -> dict:
    q = pd.read_csv(VAL / "curve_3pool_by_event_type.csv")
    for c in ("swap", "add_liq", "rm_liq", "rm_one", "rm_imb", "no_pool_event"):
        q[c] = q[c].map(truthy)
    liq = q["add_liq"] | q["rm_liq"] | q["rm_one"] | q["rm_imb"]
    q["class"] = "none"
    q.loc[q["swap"] & ~liq, "class"] = "swap_only"
    q.loc[~q["swap"] & liq, "class"] = "liquidity_only"
    q.loc[q["swap"] & liq, "class"] = "swap_and_liquidity"
    out = {"window_utc": [str(LO), str(HI)], "units": "millions of token units, net into the pool (in minus out)"}
    for tok, g in q.groupby("token"):
        net = g.groupby("class")["net_in"].sum() / 1e6
        out[tok] = {k: round(float(net.get(k, 0.0)), 2) for k in ("swap_only", "liquidity_only", "swap_and_liquidity",
                                                                    "none")}
        out[tok]["total"] = round(float(g["net_in"].sum()) / 1e6, 2)
        out[tok]["transfers_in_mixed_transactions"] = int(g.loc[g["class"] == "swap_and_liquidity", "n_transfers"].sum())
    out["sum"] = {k: round(sum(out[t][k] for t in ("USDC", "USDT", "DAI")), 2)
                  for k in ("swap_only", "liquidity_only", "swap_and_liquidity", "none", "total")}
    # The committed hourly extract over the same window must give the same totals.
    c = pd.read_csv(DATA / "curve_3pool_hourly.csv")
    c["hour"] = pd.to_datetime(c["hour"].str.replace(" UTC", "", regex=False))
    w = c[(c["hour"] >= LO) & (c["hour"] < HI)]
    ext = {t: round(float((g["pool_inflow"].sum() - g["pool_outflow"].sum()) / 1e6), 2) for t, g in w.groupby("token")}
    out["committed_extract_totals"] = ext
    out["split_reproduces_extract"] = all(abs(out[t]["total"] - ext[t]) <= 0.02 for t in ("USDC", "USDT", "DAI"))
    if not out["split_reproduces_extract"]:
        raise SystemExit("the event-type split does not reproduce the committed extract: %s" % out)
    return out


def queue() -> dict:
    q = pd.read_csv(VAL / "queue_senders_complete_logs.csv")
    out = {"rule": "USDC transfers into the burn wallets (src circle) or the PSM (src psm); transfers from the zero "
                   "address excluded; a sender counts if its period value is positive; shares are of the period's "
                   "complete value"}
    for src in ("circle", "psm"):
        for period in ("base", "stress"):
            r = q[(q["src"] == src) & (q["period"] == period) & (q["day"].isna() | (q["day"].astype(str) == ""))]
            if len(r) != 1:
                r = q[(q["src"] == src) & (q["period"] == period)].tail(1)
            r = r.iloc[0]
            v = float(r["value"])
            out["%s_%s" % (src, period)] = {
                "senders": int(r["n_senders_pos"]), "senders_any_value": int(r["n_senders_any"]),
                "value_usd": round(v, 0), "top5_share": round(float(r["top5_value"]) / v, 4),
                "top10_share": round(float(r["top10_value"]) / v, 4),
                "senders_ge_25177": int(r["n_ge25177"]), "value_share_ge_25177": round(float(r["v_ge25177"]) / v, 4),
                "senders_ge_100k": int(r["n_ge100k"]), "senders_ge_1m": int(r["n_ge1m"]),
            }
    daily = q[(q["src"] == "circle") & (q["period"] == "all")].copy()
    daily["day"] = daily["day"].astype(str).str[:10]
    out["circle_by_day"] = {d: {"senders": int(n), "value_musd": round(float(v) / 1e6, 1)}
                            for d, n, v in zip(daily["day"], daily["n_senders_pos"], daily["value"])}
    # Table 4's printed values (data/microdata/d5_findings_summary.json) must reproduce on complete logs.
    d5 = json.load(open(DATA / "microdata" / "d5_findings_summary.json"))["findings"]["a_redeemer_concentration"]
    st, bs = out["circle_stress"], out["circle_base"]
    out["reproduces_table4"] = {
        "stress_668_senders": st["senders"] == d5["queue_stress_mar10_14"]["distinct_senders"],
        "stress_value": abs(st["value_usd"] - d5["queue_stress_mar10_14"]["total_usd"]) < 5e5,
        "stress_top5_top10": abs(st["top5_share"] - d5["queue_stress_mar10_14"]["top5_share"]) < 5e-4
        and abs(st["top10_share"] - d5["queue_stress_mar10_14"]["top10_share"]) < 5e-4,
        "base_328_senders": bs["senders"] == d5["queue_baseline_mar03_07"]["distinct_senders"],
        "base_value": abs(bs["value_usd"] - d5["queue_baseline_mar03_07"]["total_usd"]) < 5e5,
        "base_top5_top10": abs(bs["top5_share"] - d5["queue_baseline_mar03_07"]["top5_share"]) < 5e-4
        and abs(bs["top10_share"] - d5["queue_baseline_mar03_07"]["top10_share"]) < 5e-4,
    }
    return out


def main() -> None:
    R = {"curve_3pool_by_event_type": curve_split(), "queue_senders_complete_logs": queue()}
    OUT.write_text(json.dumps(R, indent=1) + "\n", encoding="utf-8")
    print(json.dumps(R, indent=1))


if __name__ == "__main__":
    main()
