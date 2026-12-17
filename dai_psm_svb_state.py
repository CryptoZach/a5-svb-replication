#!/usr/bin/env python3
"""DAI's USDC exposure and the PSM's governance parameters around the SVB weekend, from archive-node state.

Why: A5 v3.6 printed DAI's USDC exposure as 0.329 ("approximately 32.9 percent of DAI backing in USDC before the
event") with no producer (data/variable_definitions.md row 11 gave the source only as "On-chain"), and described
MakerDAO's USDC peg stability module (PSM) as fixed-rate code without its fee or its debt-ceiling limit. This script
reads both from Ethereum state so that every v3.7 figure on them has a producer. It adapts the A3 correction's
reader, handoff/evidence/a3_usdt_correction_2026-10-21/measure_pre_svb_psm_share.py, and keeps its two-endpoint
agreement check: every value is read at the same block on two independent public RPC endpoints, and the run fails
unless both return identical bytes.

Definition used by A5 v3.7 (Table A1, `usdc_exposure_pct` for DAI): the USDC held by the PSM's GemJoin adapter,
USDC.balanceOf(MCD_JOIN_PSM_USDC_A), divided by all DAI issued, Vat.debt(), at the last block before the PIN below.
DAI's ERC-20 supply is reported beside it as the alternative denominator (it omits DAI held inside the Vat, such as
Dai Savings Rate deposits). PIN is the last block before the hour of SVB Financial Group's March 8, 2023 after-close
announcement (released 16:06 EST, 21:06 UTC; 8-K accepted 17:16 EST; sources/svb_timeline_2023-03/), so that no
SVB-driven flow enters the assignment; the exposure at the market onset (2023-03-10 21:00 UTC, event hour 0) is
reported beside it.

Reads at each block:
  USDC.balanceOf(MCD_JOIN_PSM_USDC_A)   USDC the PSM custodies (equal to the PSM ilk's debt, Art x rate)
  USDC.balanceOf(MCD_JOIN_USDC_A, _B)   USDC in the legacy USDC vaults (reported; not in the exposure)
  DAI.totalSupply()                     ERC-20 DAI
  Vat.debt()                            all DAI issued [rad], internal balances included
  Vat.ilks(PSM-USDC-A)                  the PSM ilk: Art, rate, spot, line (its debt ceiling) and dust
  DssAutoLine.ilks(PSM-USDC-A)          the debt-ceiling instant access module: maximum line, gap, ttl, last block
                                        it ran, and the time of its last increase. It lets anyone raise the PSM's
                                        ceiling to debt + gap once ttl seconds have passed since the last increase,
                                        so the "950 million USDC daily cap" of Du, Sonawane, and Watsky (2025) is a
                                        rolling window measured from the last increase, not a calendar day.
  DssPsm.tin(), DssPsm.tout()           the fee on USDC sold into and bought out of the PSM [wad; 1e16 = 1 percent]

Usage: python3 -I dai_psm_svb_state.py    (needs network access to the two RPC endpoints below)
Writes dai_psm_svb_state.json beside this script (deterministic: no run timestamp inside it).
Addresses: Sky chainlog, captured 2026-10-17 at research_content/cited_research/Uncategorized_Reading_Additions/
a3_reserve_sources_2026-10-17/sky_chainlog_mainnet_active_2026-10-17.json; these were the live contracts in 2023.
"""
import json
import time
import urllib.request
from datetime import datetime, timedelta, timezone
from pathlib import Path

HERE = Path(__file__).resolve().parent
OUT = HERE / "dai_psm_svb_state.json"
UA = "Mozilla/5.0 (X11; Linux x86_64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/126.0 Safari/537.36"
RPCS = ["https://eth.drpc.org", "https://rpc.mevblocker.io"]

USDC = "0xA0b86991c6218b36c1d19D4a2e9Eb0cE3606eB48"
DAI = "0x6B175474E89094C44Da98b954EedeAC495271d0F"
VAT = "0x35D1b3F3D7966A1DFe207aa4514C12a259A0492B"
JOIN_PSM = "0x0A59649758aa4d66E25f08Dd01271e891fe52199"   # MCD_JOIN_PSM_USDC_A
PSM = "0x89B78CfA322F6C5dE0aBcEecab66Aee45393cC5A"        # MCD_PSM_USDC_A
JOIN_USDC_A = "0xA191e578a6736167326d05c119CE0c90849E84B7"
JOIN_USDC_B = "0x2600004fd1585f7270756DDc88aD9cfA10dD0428"
AUTOLINE = "0xC7Bdd1F2B16447dcf3dE045C4a039A60EC2f0ba3"   # MCD_IAM_AUTO_LINE
ILK = "PSM-USDC-A".encode().ljust(32, b"\0").hex()

# Selectors are keccak256 of the signature, first four bytes: balanceOf(address) 0x70a08231, totalSupply()
# 0x18160ddd, debt() 0x0dca59c1, ilks(bytes32) 0xd9638d36 (Vat and DssAutoLine share it), tin() 0x568d4b6f,
# tout() 0xfae036d5.
def pad(addr):
    return addr.lower().replace("0x", "").rjust(64, "0")


CALLS = {
    "psm_usdc": (USDC, "0x70a08231" + pad(JOIN_PSM)),
    "usdc_a_vault_usdc": (USDC, "0x70a08231" + pad(JOIN_USDC_A)),
    "usdc_b_vault_usdc": (USDC, "0x70a08231" + pad(JOIN_USDC_B)),
    "dai_erc20_supply": (DAI, "0x18160ddd"),
    "vat_debt": (VAT, "0x0dca59c1"),
    "vat_ilk_psm": (VAT, "0xd9638d36" + ILK),
    "autoline_ilk_psm": (AUTOLINE, "0xd9638d36" + ILK),
    "psm_tin": (PSM, "0x568d4b6f"),
    "psm_tout": (PSM, "0xfae036d5"),
}

PIN = "pre_announcement"
# Exclusive bounds, UTC: each target reads the last block whose timestamp is strictly earlier.
PINS = {
    "a3_2023-02-28_end": "2023-03-01T00:00:00Z",   # reproduces the A3 reader's 2023-02-28 23:59:59 row
    "pre_announcement": "2023-03-08T21:00:00Z",    # 16:00 EST close; SVB's release followed at 21:06 UTC
    "a3_2023-03-09_end": "2023-03-10T00:00:00Z",   # reproduces the A3 reader's 2023-03-09 23:59:59 row
    "pre_closure": "2023-03-10T16:15:00Z",         # California closed SVB, FDIC receiver, 11:15 a.m. EST
    "pre_onset": "2023-03-10T21:00:00Z",           # event hour 0, the panel's `post` origin
}
HOURLY_FROM, HOURLY_TO = "2023-03-10T16:00:00Z", "2023-03-13T18:00:00Z"


def ts_of(iso):
    return int(datetime.strptime(iso, "%Y-%m-%dT%H:%M:%SZ").replace(tzinfo=timezone.utc).timestamp())


def iso_of(t):
    return datetime.fromtimestamp(t, timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


def rpc(url, method, params):
    for attempt in range(8):
        body = json.dumps({"jsonrpc": "2.0", "id": 1, "method": method, "params": params}).encode()
        req = urllib.request.Request(url, data=body, headers={"content-type": "application/json", "User-Agent": UA})
        try:
            r = json.loads(urllib.request.urlopen(req, timeout=40).read().decode())
        except Exception:
            time.sleep(2 * (attempt + 1))
            continue
        if "error" in r or "result" not in r:
            time.sleep(2 * (attempt + 1))
            continue
        return r["result"]
    raise RuntimeError(f"{url} {method} unavailable after retries")


_TS = {}


def block_ts(n, url=RPCS[0]):
    if (url, n) not in _TS:
        _TS[(url, n)] = int(rpc(url, "eth_getBlockByNumber", [hex(n), False])["timestamp"], 16)
    return _TS[(url, n)]


def last_block_before(t, hint):
    """Highest block with timestamp < t. hint is (block, timestamp) near t; post-merge slots are 12 seconds."""
    guess = hint[0] + (t - 1 - hint[1]) // 12
    lo, hi = guess - 40, guess + 40
    while block_ts(lo) >= t:
        lo -= 200
    while block_ts(hi) < t:
        hi += 200
    while hi - lo > 1:
        mid = (lo + hi) // 2
        if block_ts(mid) < t:
            lo = mid
        else:
            hi = mid
    return lo


def word(hexstr, i):
    h = hexstr[2:]
    return int(h[64 * i:64 * (i + 1)], 16)


def read_block(blk):
    per = {}
    for url in RPCS:
        raw = {k: rpc(url, "eth_call", [{"to": to, "data": data}, hex(blk)]) for k, (to, data) in CALLS.items()}
        per[url] = {"ts": block_ts(blk, url), "raw": raw}
    a, b = per[RPCS[0]], per[RPCS[1]]
    agree = a["ts"] == b["ts"] and all(a["raw"][k] == b["raw"][k] for k in CALLS)
    raw = a["raw"]
    psm_usdc = int(raw["psm_usdc"], 16) / 1e6
    vat_debt = int(raw["vat_debt"], 16) / 1e45
    dai_supply = int(raw["dai_erc20_supply"], 16) / 1e18
    art, rate = word(raw["vat_ilk_psm"], 0), word(raw["vat_ilk_psm"], 1)
    return {
        "block": blk,
        "block_time_utc": iso_of(a["ts"]),
        "endpoints_agree": agree,
        "psm_usdc": round(psm_usdc, 2),
        "psm_ilk_debt_dai": round(art * rate / 1e45, 2),
        "psm_ilk_line_dai": round(word(raw["vat_ilk_psm"], 3) / 1e45, 2),
        "usdc_a_b_vaults_usdc": round((int(raw["usdc_a_vault_usdc"], 16) + int(raw["usdc_b_vault_usdc"], 16)) / 1e6, 2),
        "dai_erc20_supply": round(dai_supply, 2),
        "vat_debt_dai": round(vat_debt, 2),
        "share_psm_usdc_of_vat_debt": round(psm_usdc / vat_debt, 6),
        "share_psm_usdc_of_dai_erc20": round(psm_usdc / dai_supply, 6),
        "autoline_max_line_dai": round(word(raw["autoline_ilk_psm"], 0) / 1e45, 2),
        "autoline_gap_dai": round(word(raw["autoline_ilk_psm"], 1) / 1e45, 2),
        "autoline_ttl_seconds": word(raw["autoline_ilk_psm"], 2),
        "autoline_last_block": word(raw["autoline_ilk_psm"], 3),
        "autoline_last_increase_utc": iso_of(word(raw["autoline_ilk_psm"], 4)),
        "psm_tin": word(raw["psm_tin"], 0) / 1e18,
        "psm_tout": word(raw["psm_tout"], 0) / 1e18,
    }


def main():
    start = time.time()
    lo_ref = 16_700_000
    hint = (lo_ref, block_ts(lo_ref))
    pins = {}
    for label, iso in PINS.items():
        blk = last_block_before(ts_of(iso), hint)
        hint = (blk, block_ts(blk))
        pins[label] = {"bound_exclusive_utc": iso, **read_block(blk)}
        p = pins[label]
        print(f"{label:<20} block {blk} {p['block_time_utc']} agree={p['endpoints_agree']} PSM {p['psm_usdc']/1e9:.3f}B "
              f"Vat.debt {p['vat_debt_dai']/1e9:.3f}B share {p['share_psm_usdc_of_vat_debt']:.4f} "
              f"(ERC-20 {p['share_psm_usdc_of_dai_erc20']:.4f}) line {p['psm_ilk_line_dai']/1e9:.3f}B "
              f"gap {p['autoline_gap_dai']/1e6:.0f}M ttl {p['autoline_ttl_seconds']}s tin {p['psm_tin']} tout {p['psm_tout']}",
              flush=True)
    hourly = []
    t, t_end = ts_of(HOURLY_FROM), ts_of(HOURLY_TO)
    while t <= t_end:
        blk = last_block_before(t, hint)
        hint = (blk, block_ts(blk))
        row = {"bound_exclusive_utc": iso_of(t), **read_block(blk)}
        hourly.append(row)
        print(f"{row['bound_exclusive_utc']} block {blk} agree={row['endpoints_agree']} debt {row['psm_ilk_debt_dai']/1e9:.3f}B "
              f"line {row['psm_ilk_line_dai']/1e9:.3f}B headroom {(row['psm_ilk_line_dai']-row['psm_ilk_debt_dai'])/1e6:.0f}M "
              f"lastInc {row['autoline_last_increase_utc']} gap {row['autoline_gap_dai']/1e6:.0f}M tin {row['psm_tin']}",
              flush=True)
        t += 3600
    all_rows = list(pins.values()) + hourly
    agree_all = all(r["endpoints_agree"] for r in all_rows)
    p = pins[PIN]
    out = {
        "definition": "USDC.balanceOf(MCD_JOIN_PSM_USDC_A) / Vat.debt() at the last block before the pin bound",
        "pin": PIN,
        "pin_bound_exclusive_utc": PINS[PIN],
        "dai_usdc_exposure": round(p["share_psm_usdc_of_vat_debt"], 3),
        "dai_usdc_exposure_erc20_denominator": round(p["share_psm_usdc_of_dai_erc20"], 3),
        "dai_usdc_exposure_at_onset": round(pins["pre_onset"]["share_psm_usdc_of_vat_debt"], 3),
        "endpoints": RPCS,
        "endpoints_agree_every_block": agree_all,
        "addresses": {"USDC": USDC, "MCD_DAI": DAI, "MCD_VAT": VAT, "MCD_JOIN_PSM_USDC_A": JOIN_PSM,
                      "MCD_PSM_USDC_A": PSM, "MCD_JOIN_USDC_A": JOIN_USDC_A, "MCD_JOIN_USDC_B": JOIN_USDC_B,
                      "MCD_IAM_AUTO_LINE": AUTOLINE},
        "pins": pins,
        "hourly": hourly,
    }
    OUT.write_text(json.dumps(out, indent=1) + "\n")
    print(f"pin {PIN}: DAI USDC exposure {out['dai_usdc_exposure']} (ERC-20 denominator "
          f"{out['dai_usdc_exposure_erc20_denominator']}; at onset {out['dai_usdc_exposure_at_onset']}); "
          f"endpoints agree at every block: {agree_all}; {time.time() - start:.0f}s; wrote {OUT.name}")
    if not agree_all:
        raise SystemExit("endpoint disagreement: output written for inspection, but not usable")


if __name__ == "__main__":
    main()
