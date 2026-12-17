#!/usr/bin/env python3
"""Depth and duration of the April 2025 FDUSD discount against USDC's March 2023 discount (A5 Section 8.2).

Why: A5 v3.6 said FDUSD's discount "reached only about 0.87" and "stayed shallow and self-cured". A $0.87 low is as
deep as USDC's own venue lows in March 2023, so the contrast the epilogue relies on is duration, not depth. This
script measures both from committed data, on the same thresholds, so the v3.7 sentence has a producer:
  FDUSD: Binance FDUSDUSDT one-minute klines, data/fdusd_binance_1m_2025-04/ (April 1 to 3, 2025; SHA256-verified
         against Binance checksums), lows and closes.
  USDC:  the hourly DEX VWAP panel (data/svb_did_panel_hourly.csv) and the minute DEX VWAP series
         (data/usdc_minute_vwap.csv, March 10 to 13, 2023), the archive's own price series.

Run (from data/, per README):  cd data && python3 ../fdusd_depth_duration.py
Writes fdusd_depth_duration.json next to this script. Read-only on the data.
"""
import csv
import json
from datetime import datetime, timezone
from pathlib import Path

HERE = Path(__file__).resolve().parent
DATA = HERE / "data"
OUT = HERE / "fdusd_depth_duration.json"
THRESH = 0.97
RECOVERED = 0.99


def utc(us):
    return datetime.fromtimestamp(us / 1e6, timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


def longest_run(flags):
    best = cur = 0
    for f in flags:
        cur = cur + 1 if f else 0
        best = max(best, cur)
    return best


rows = []
for day in ["2025-04-01", "2025-04-02", "2025-04-03"]:
    with open(DATA / "fdusd_binance_1m_2025-04" / f"FDUSDUSDT-1m-{day}.csv") as fh:
        for r in csv.reader(fh):
            rows.append({"t": int(r[0]), "low": float(r[3]), "close": float(r[4])})
rows.sort(key=lambda x: x["t"])
low = min(rows, key=lambda x: x["low"])
below_close = [x for x in rows if x["close"] < THRESH]
after_low = [x for x in rows if x["t"] > low["t"]]
recover = next((x for x in after_low if x["close"] >= RECOVERED), None)
fdusd = {
    "minutes": len(rows),
    "low": low["low"],
    "low_minute_utc": utc(low["t"]),
    "minutes_low_below_0.97": sum(x["low"] < THRESH for x in rows),
    "minutes_close_below_0.97": len(below_close),
    "longest_run_close_below_0.97_minutes": longest_run([x["close"] < THRESH for x in rows]),
    "first_close_below_0.97_utc": utc(below_close[0]["t"]) if below_close else None,
    "last_close_below_0.97_utc": utc(below_close[-1]["t"]) if below_close else None,
    "first_close_at_or_above_0.99_after_low_utc": utc(recover["t"]) if recover else None,
}

with open(DATA / "svb_did_panel_hourly.csv") as fh:
    hourly = [r for r in csv.DictReader(fh) if r["token"] == "USDC" and r["price"]]
hourly = [{"ts": r["timestamp"], "p": float(r["price"]), "h": int(r["hours_from_event"])} for r in hourly
          if -72 <= int(r["hours_from_event"]) <= 72 and float(r["price"]) >= 0.80]  # the archive's USDC screen
hb = [r for r in hourly if r["p"] < THRESH]
usdc_hourly = {
    "hourly_low": min(r["p"] for r in hourly),
    "hourly_low_event_hour": min(hourly, key=lambda r: r["p"])["h"],
    "hours_below_0.97": len(hb),
    "longest_run_hours_below_0.97": longest_run([r["p"] < THRESH for r in sorted(hourly, key=lambda r: r["h"])]),
    "first_hour_below_0.97": hb[0]["ts"] if hb else None,
    "last_hour_below_0.97": hb[-1]["ts"] if hb else None,
}
with open(DATA / "usdc_minute_vwap.csv") as fh:
    minute = [{"m": r["minute"], "p": float(r["vwap_usd"])} for r in csv.DictReader(fh) if r["vwap_usd"]]
mb = [r for r in minute if r["p"] < THRESH]
usdc_minute = {
    "minutes_observed": len(minute),
    "minutes_below_0.97": len(mb),
    "first_minute_below_0.97": mb[0]["m"] if mb else None,
    "last_minute_below_0.97": mb[-1]["m"] if mb else None,
    "minute_low": min(r["p"] for r in minute),
}
out = {"threshold": THRESH, "fdusd_binance_1m": fdusd, "usdc_hourly_dex_vwap": usdc_hourly,
       "usdc_minute_dex_vwap": usdc_minute}
OUT.write_text(json.dumps(out, indent=1) + "\n")
print(json.dumps(out, indent=1))
