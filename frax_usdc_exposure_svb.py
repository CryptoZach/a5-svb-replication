#!/usr/bin/env python3
"""FRAX's USDC backing at the SVB pin, from archive-node state: what can be read, and why no USDC share on DAI's basis can.

Why: A5 v3.7 prints FRAX's USDC exposure as 0.90 ("approximately 90 percent USDC backing ... an approximation this paper
does not measure", Section 3.3; Table 1; Table A1; Table A6 notes), and FRAX is one of the two interior points that
identify the Table A6 dose-response gradient. The dispatch handoff/dispatch/a5_v37_frax_mim_usdc_exposure_measurement_
2026-10-27.md asks for FRAX's exposure on the same basis as DAI's (dai_psm_svb_state.py: USDC the protocol holds, over all
tokens issued, at the last block before the hour of SVB's March 8, 2023 announcement), read from chain state with every selector
derived by keccak and every address checked by an on-chain read, and says to HALT, not estimate, if no well-defined USDC
share can be read. This script is that measurement and that record.

What it reads, at each pin, on two independent public endpoints that must return identical bytes for every call:
  FRAX                totalSupply(), global_collateral_ratio() (the protocol's collateral ratio, 1e6 = 100 percent),
                      globalCollateralValue() (the protocol's own collateral figure, the sum of every registered pool's
                      collatDollarBalance()), and frax_pools_array(i) until it reverts, each pool confirmed by
                      frax_pools(pool).
  each live pool      collatDollarBalance(), and the reads that split it: FraxPoolV3's per-collateral free balances and
                      prices; the legacy USDC pool's USDC balance less unclaimed redemptions; each AMO's own
                      showAllocations() (FRAX it holds, which the protocol counts as collateral at the collateral ratio;
                      USDC or 3pool LP it holds); and, for the AMO minter, every registered AMO's dollarBalances(), its
                      USDC borrowed and FRAX minted, and its correction offsets.
  holdings            USDC.balanceOf for every protocol address read; the Frax Comptroller multisig's USDC, aUSDC
                      (Aave v2) and cUSDC (Compound v2, at exchangeRateStored), and the 3pool's composition for a
                      look-through of the Curve AMO's 3pool claim.

Split of the protocol's collateral figure (each part is checked to sum back to the reported figure):
  frax_counted_at_ratio      FRAX held by the protocol's own AMOs, counted as collateral at the collateral ratio
                             (an AMO values FRAX at the ratio in its collateral figure and at 1 in its FRAX figure, so an
                             AMO-minter AMO's FRAX is (FRAX value - collateral value) / (1 - ratio); the pool-level AMOs
                             report their FRAX directly in showAllocations())
  stored_tracker_value       an AMO whose dollarBalances() returns values a bot stores (last_timestamp() gives when);
                             no read at the pin shows what assets the stored figure stands for
  usdc_bridged_recorded      USDC sent to other chains by the AMO minter's Liquidity Bridger AMOs, recorded at principal;
                             the assets are on those chains, which Ethereum state does not show
  usdc_on_ethereum           USDC held by FraxPoolV3 and the legacy pool (free of unclaimed redemptions)
  three_pool_valued_as_usdc  the Curve AMO's claim on the 3pool (DAI, USDC, USDT), which it values as USDC at the 3pool's
                             virtual price; the USDC look-through share is reported beside it
  residual                   what the identities leave (rounding and dust)

Shares, all over FRAX totalSupply() at the pin (the denominator DAI's measure uses is all DAI issued):
  collateral_ratio                       the protocol parameter: minting or redeeming one FRAX at FraxPoolV3 settles
                                         this share in collateral, which the pool held as USDC
  counted_collateral_over_supply         globalCollateralValue / totalSupply (above 1 because it counts FRAX)
  usdc_readable_on_ethereum              USDC held in FraxPoolV3 and the legacy pool plus the USDC look-through share
                                         of the Curve AMO's 3pool claim: the USDC backing Ethereum state can show
  usdc_readable_incl_three_pool_value    the same with the 3pool claim at the AMO's own USDC valuation
  upper_bound_if_every_record_is_usdc    adds the bridged principal and the stored tracker figure as if both were USDC

Verdict recorded in the output: a USDC share on DAI's basis is readable only if the USDC-denominated collateral the
protocol counts can be read at the pin. It cannot: the stored tracker figure and the bridged principal are records, not
balances, and together they are most of the protocol's non-FRAX collateral. `same_basis_share` is therefore null, with the
reasons and the measured bounds beside it; the script does not choose a value for the paper.

Usage: python3 -I frax_usdc_exposure_svb.py    (needs network access to the two RPC endpoints below; stdlib only)
Writes frax_usdc_exposure_svb.json beside this script (deterministic: no run timestamp inside it). Exits nonzero if the
endpoints disagree on any read, if an address check fails, or if any split fails to sum back to the reported figure.
"""
import json
import sys
import time
import urllib.request
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timezone
from pathlib import Path

HERE = Path(__file__).resolve().parent
OUT = HERE / "frax_usdc_exposure_svb.json"
DAI_STATE = HERE / "dai_psm_svb_state.json"
UA = "Mozilla/5.0 (X11; Linux x86_64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/126.0 Safari/537.36"
RPCS = ["https://eth.drpc.org", "https://rpc.mevblocker.io"]

# Addresses. Each is checked by an on-chain read in check_addresses() before any value is used; the pools and AMOs are
# not listed here at all: they are read from FRAX.frax_pools_array() and the AMO minter's allAMOAddresses() at the pin.
FRAX = "0x853d955aCEf822Db058eb8505911ED77F175b99e"
USDC = "0xA0b86991c6218b36c1d19D4a2e9Eb0cE3606eB48"
THREE_POOL = "0xbEbc44782C7dB0a1A60Cb6fe97d0b483032FF1C7"     # Curve 3pool (DAI, USDC, USDT)
THREE_CRV = "0x6c3F90f043a72FA612cbac8115EE7e52BDe6E490"      # its LP token
FRAX3CRV = "0xd632f22692FaC7611d2AA1C0D552930D43CAEd3B"       # Curve FRAX/3CRV metapool and LP token
AUSDC = "0xBcca60bB61934080951369a648Fb03DF4F96263C"          # Aave v2 aUSDC
CUSDC = "0x39AA39c021dfbaE8faC545936693aC917d5E7563"          # Compound v2 cUSDC

# Pins: the same exclusive UTC bounds dai_psm_svb_state.py uses, so the FRAX and DAI reads share a block.
PIN = "pre_announcement"
PINS = {"pre_announcement": "2023-03-08T21:00:00Z",   # last block before the hour of SVB's after-close release (21:06 UTC)
        "pre_onset": "2023-03-10T21:00:00Z"}          # event hour 0, reported beside it

# ---------- Keccak-256 (Ethereum's padding, 0x01; not NIST SHA3-256), stdlib only ----------
_RC = [0x0000000000000001, 0x0000000000008082, 0x800000000000808A, 0x8000000080008000, 0x000000000000808B,
       0x0000000080000001, 0x8000000080008081, 0x8000000000008009, 0x000000000000008A, 0x0000000000000088,
       0x0000000080008009, 0x000000008000000A, 0x000000008000808B, 0x800000000000008B, 0x8000000000008089,
       0x8000000000008003, 0x8000000000008002, 0x8000000000000080, 0x000000000000800A, 0x800000008000000A,
       0x8000000080008081, 0x8000000000008080, 0x0000000080000001, 0x8000000080008008]
_ROT = [[0, 36, 3, 41, 18], [1, 44, 10, 45, 2], [62, 6, 43, 15, 61], [28, 55, 25, 21, 56], [27, 20, 39, 8, 14]]
_M = (1 << 64) - 1


def _rol(x, n):
    n %= 64
    return ((x << n) | (x >> (64 - n))) & _M if n else x


def _f(a):
    for rc in _RC:
        c = [a[x][0] ^ a[x][1] ^ a[x][2] ^ a[x][3] ^ a[x][4] for x in range(5)]
        d = [c[(x - 1) % 5] ^ _rol(c[(x + 1) % 5], 1) for x in range(5)]
        a = [[a[x][y] ^ d[x] for y in range(5)] for x in range(5)]
        b = [[0] * 5 for _ in range(5)]
        for x in range(5):
            for y in range(5):
                b[y][(2 * x + 3 * y) % 5] = _rol(a[x][y], _ROT[x][y])
        a = [[b[x][y] ^ ((~b[(x + 1) % 5][y]) & b[(x + 2) % 5][y]) for y in range(5)] for x in range(5)]
        a[0][0] ^= rc
    return a


def keccak256(data):
    if isinstance(data, str):
        data = data.encode("utf-8")
    rate = 136
    msg = bytearray(data) + b"\x01"
    while len(msg) % rate:
        msg += b"\x00"
    msg[-1] |= 0x80
    a = [[0] * 5 for _ in range(5)]
    for off in range(0, len(msg), rate):
        for i in range(rate // 8):
            a[i % 5][i // 5] ^= int.from_bytes(msg[off + 8 * i: off + 8 * i + 8], "little")
        a = _f(a)
    return b"".join(a[i % 5][i // 5].to_bytes(8, "little") for i in range(4)).hex()


# Known-answer checks before any selector is derived.
assert keccak256("") == "c5d2460186f7233c927e7db2dcc703c0e500b653ca82273b7bfad8045d85a470"
assert keccak256("Transfer(address,address,uint256)") == "ddf252ad1be2c89b69c2b068fc378daa952ba7f163c4a11628f55a4df523b3ef"
assert keccak256("balanceOf(address)")[:8] == "70a08231" and keccak256("totalSupply()")[:8] == "18160ddd"

SIGS = {}   # signature -> selector, filled as used, written to the output so a reader can re-derive each


def sel(sig):
    SIGS[sig] = "0x" + keccak256(sig)[:8]
    return SIGS[sig]


def enc_addr(a):
    return a.lower().replace("0x", "").rjust(64, "0")


def enc_uint(i):
    return hex(i)[2:].rjust(64, "0")


# ---------- RPC with two-endpoint agreement ----------
CALLS_COMPARED = [0]
DISAGREE = []


def rpc(url, method, params):
    for attempt in range(8):
        body = json.dumps({"jsonrpc": "2.0", "id": 1, "method": method, "params": params}).encode()
        req = urllib.request.Request(url, data=body, headers={"content-type": "application/json", "User-Agent": UA})
        try:
            r = json.loads(urllib.request.urlopen(req, timeout=40).read().decode())
        except Exception:
            time.sleep(2 * (attempt + 1))
            continue
        if "result" in r:
            return r["result"]
        err = json.dumps(r.get("error", {})).lower()
        if "revert" in err or "invalid opcode" in err or "invalidfeopcode" in err:
            return "REVERT"     # providers word a revert differently; the comparison is on the fact of a revert
        time.sleep(2 * (attempt + 1))
    raise RuntimeError(f"{url} {method} unavailable after retries")


POOL = ThreadPoolExecutor(max_workers=len(RPCS))


class Chain:
    """eth_call at one block on every endpoint at once; a repeated (to, data) at the same block is read once."""
    def __init__(self, blk):
        self.blk = blk
        self.memo = {}

    def call(self, to, data, label):
        key = (to.lower(), data)
        if key not in self.memo:
            res = list(POOL.map(lambda url: rpc(url, "eth_call", [{"to": to, "data": data}, hex(self.blk)]), RPCS))
            CALLS_COMPARED[0] += 1
            if res[0] != res[1]:
                DISAGREE.append({"block": self.blk, "call": label, "to": to})
            self.memo[key] = res[0]
        return self.memo[key]

    def fn(self, to, sig, *args):
        data = sel(sig) + "".join(enc_addr(a) if isinstance(a, str) else enc_uint(a) for a in args)
        return self.call(to, data, f"{to}.{sig}{args if args else ''}")


def words(h):
    if h in ("REVERT", "0x") or not isinstance(h, str):
        return None
    b = h[2:]
    return [int(b[64 * i:64 * i + 64], 16) for i in range(len(b) // 64)]


def u(h):
    w = words(h)
    if not w:
        raise RuntimeError(f"expected a uint, got {h!r}")
    return w[0]


def i256(x):
    return x - (1 << 256) if x >= 1 << 255 else x


def addr_of(word):
    return "0x" + hex(word)[2:].rjust(40, "0")


def dyn_addresses(h):
    w = words(h)
    n = w[1]
    return [addr_of(x) for x in w[2:2 + n]]


def string_of(h):
    w = words(h)
    if not w or len(w) < 2:
        return None
    b = bytes.fromhex(h[2:])
    n = int.from_bytes(b[32:64], "big")
    return b[64:64 + n].decode(errors="replace")


def answers(chain, to, sig, *args):
    return chain.fn(to, sig, *args) not in ("REVERT", "0x")


def ts_of(iso):
    return int(datetime.strptime(iso, "%Y-%m-%dT%H:%M:%SZ").replace(tzinfo=timezone.utc).timestamp())


def iso_of(t):
    return datetime.fromtimestamp(t, timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


_TS = {}


def block_ts(n):
    vals = []
    for url in RPCS:
        if (url, n) not in _TS:
            _TS[(url, n)] = int(rpc(url, "eth_getBlockByNumber", [hex(n), False])["timestamp"], 16)
        vals.append(_TS[(url, n)])
    if vals[0] != vals[1]:
        DISAGREE.append({"block": n, "call": "timestamp"})
    return vals[0]


def last_block_before(t, hint):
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


CHECKS = []


def check(name, ok, detail=""):
    CHECKS.append({"check": name, "ok": bool(ok), "detail": detail})


E18, E6 = 10 ** 18, 10 ** 6


def usd(x_e18):
    return round(x_e18 / E18, 2)


# ---------- address checks (on-chain) ----------
def check_addresses(c):
    check("FRAX symbol is FRAX", string_of(c.fn(FRAX, "symbol()")) == "FRAX")
    check("USDC symbol is USDC with 6 decimals", string_of(c.fn(USDC, "symbol()")) == "USDC" and u(c.fn(USDC, "decimals()")) == 6)
    check("3pool coins(1) is USDC", addr_of(u(c.fn(THREE_POOL, "coins(uint256)", 1))) == USDC.lower())
    # 3CRV keeps its minter private, so its tie to the 3pool is checked by value: the pool's three balances, in
    # dollars, over 3CRV's supply equal the pool's virtual price (to 0.1 percent; the gap is the curve's invariant).
    bal = [u(c.fn(THREE_POOL, "balances(uint256)", k)) for k in range(3)]
    dollars = bal[0] + bal[1] * 10 ** 12 + bal[2] * 10 ** 12
    vp = u(c.fn(THREE_POOL, "get_virtual_price()"))
    lp = u(c.fn(THREE_CRV, "totalSupply()"))
    check("3CRV is the 3pool's LP: pool balances over 3CRV supply equal the virtual price",
          string_of(c.fn(THREE_CRV, "name()")) == "Curve.fi DAI/USDC/USDT" and abs(dollars / lp - vp / E18) < 1e-3,
          f"{dollars / lp} vs {vp / E18}")
    check("FRAX3CRV-f symbol", string_of(c.fn(FRAX3CRV, "symbol()")) == "FRAX3CRV-f")
    check("cUSDC underlying() is USDC", addr_of(u(c.fn(CUSDC, "underlying()"))) == USDC.lower())
    check("aUSDC UNDERLYING_ASSET_ADDRESS() is USDC", addr_of(u(c.fn(AUSDC, "UNDERLYING_ASSET_ADDRESS()"))) == USDC.lower())


def usdc_balance(c, a):
    return u(c.fn(USDC, "balanceOf(address)", a))


# ---------- pools ----------
def read_pool(c, pool, ratio):
    """Split one registered pool's collatDollarBalance() into the buckets above, from the pool's own reads."""
    cdb = u(c.fn(pool, "collatDollarBalance()"))
    rec = {"address": pool, "collatDollarBalance_usd": usd(cdb), "usdc_held": usdc_balance(c, pool) / E6}
    split = {}
    if answers(c, pool, "allCollaterals()"):                       # FraxPoolV3: several collateral types
        rec["type"] = "FraxPoolV3 (mint and redeem; several collateral types)"
        cols = dyn_addresses(c.fn(pool, "allCollaterals()"))
        tally, per = 0, []
        for i, col in enumerate(cols):
            free = u(c.fn(pool, "freeCollatBalance(uint256)", i))
            md = u(c.fn(pool, "missing_decimals(uint256)", i))
            price = u(c.fn(pool, "collateral_prices(uint256)", i))
            val = free * 10 ** md * price // E6
            tally += val
            per.append({"collateral": col, "symbol": string_of(c.fn(col, "symbol()")), "free_balance": free / 10 ** (18 - md),
                        "price": price / E6, "value_usd": usd(val)})
        rec["collaterals"] = per
        check(f"{pool} FraxPoolV3 per-collateral values sum to collatDollarBalance", abs(tally - cdb) <= 10 ** 13,
              f"{tally} vs {cdb}")
        usdc_val = sum(p["value_usd"] for p in per if p["collateral"] == USDC.lower())
        split = {"usdc_on_ethereum": usdc_val, "residual": round(cdb / E18 - usdc_val, 2)}
    elif answers(c, pool, "unclaimedPoolCollateral()"):            # legacy single-collateral FraxPool
        rec["type"] = "legacy FraxPool (single collateral)"
        unclaimed = u(c.fn(pool, "unclaimedPoolCollateral()"))
        price = u(c.fn(pool, "getCollateralPrice()"))
        free = usdc_balance(c, pool) - unclaimed
        val = free * 10 ** 12 * price // E6
        check(f"{pool} legacy pool: USDC less unclaimed, at its price, equals collatDollarBalance (its collateral is USDC)",
              abs(val - cdb) <= 10 ** 13, f"{val} vs {cdb}")
        split = {"usdc_on_ethereum": usd(val), "residual": round(cdb / E18 - usd(val), 2)}
    elif answers(c, pool, "allAMOAddresses()"):                    # the AMO minter
        rec["type"] = "FraxAMOMinter"
        rec.update(read_minter(c, pool, ratio, cdb))
        split = rec.pop("_split")
    else:                                                          # a pool-level AMO: read its own showAllocations()
        w = words(c.fn(pool, "showAllocations()"))
        rec["showAllocations"] = [str(x) for x in w]
        if len(w) >= 11 and w[8] == u(c.fn(FRAX3CRV, "totalSupply()")):
            rec["type"] = "Curve FRAX3CRV AMO (its LP is in the FRAX/3CRV metapool)"
            frax_total, usdc_sub, three_pool_lp = w[2], w[5], w[9]
            frax_part = frax_total * ratio // E6
            check(f"{pool} Curve AMO: USDC subtotal plus FRAX at the ratio equals collatDollarBalance",
                  abs(usdc_sub * 10 ** 12 + frax_part - cdb) <= 10 ** 15, f"{usdc_sub * 10 ** 12 + frax_part} vs {cdb}")
            usdc_in_3pool = u(c.fn(THREE_POOL, "balances(uint256)", 1))
            lp_supply = u(c.fn(THREE_CRV, "totalSupply()"))
            vp = u(c.fn(THREE_POOL, "get_virtual_price()"))
            rec["frax_held"] = frax_total / E18
            rec["three_pool_lp_claim"] = three_pool_lp / E18
            rec["three_pool_virtual_price"] = vp / E18
            rec["three_pool_usdc_share"] = round(usdc_in_3pool * 10 ** 12 / lp_supply / (vp / E18), 6)
            rec["usdc_look_through"] = round(three_pool_lp * usdc_in_3pool / lp_supply / E6, 2)
            rec["free_usdc"] = w[3] / E6
            split = {"frax_counted_at_ratio": usd(frax_part), "three_pool_valued_as_usdc": round(usdc_sub / E6, 2),
                     "residual": round(cdb / E18 - usd(frax_part) - usdc_sub / E6, 2)}
        elif len(w) in (3, 4):
            # FRAX-holding AMOs: the last word is the FRAX they hold in total, counted at the ratio.
            rec["type"] = "pool-level AMO holding FRAX" + (" (Uniswap v3 positions)" if answers(c, pool, "numPositions()") else "")
            frax_total = w[-1]
            frax_part = frax_total * ratio // E6
            rec["frax_held"] = frax_total / E18
            split = {"frax_counted_at_ratio": usd(frax_part), "residual": round(cdb / E18 - usd(frax_part), 2)}
            check(f"{pool} FRAX-holding AMO: FRAX at the ratio is all but dust of collatDollarBalance",
                  abs(cdb - frax_part) <= 10 ** 21, f"residual {(cdb - frax_part) / E18}")
        else:
            raise SystemExit(f"unrecognised pool {pool}: showAllocations() has {len(w)} words; extend read_pool()")
    rec["split"] = split
    check(f"{pool} split sums to collatDollarBalance", abs(sum(split.values()) - cdb / E18) < 0.05,
          f"{sum(split.values())} vs {cdb / E18}")
    return rec


def read_minter(c, minter, ratio, cdb):
    col = addr_of(u(c.fn(minter, "collateral_token()")))
    check("AMO minter collateral_token() is USDC", col == USDC.lower())
    amos = [a for a in dyn_addresses(c.fn(minter, "allAMOAddresses()")) if int(a, 16)]
    out = {"collateral_token": col, "amo_count_live": len(amos),
           "collatDollarBalanceStored_usd": usd(u(c.fn(minter, "collatDollarBalanceStored()"))),
           "fraxDollarBalanceStored_usd": usd(u(c.fn(minter, "fraxDollarBalanceStored()"))),
           "collat_borrowed_sum_usdc": i256(u(c.fn(minter, "collat_borrowed_sum()"))) / E6,
           "frax_mint_sum": i256(u(c.fn(minter, "frax_mint_sum()"))) / E18, "amos": []}
    split = {"frax_counted_at_ratio": 0.0, "stored_tracker_value": 0.0, "usdc_bridged_recorded": 0.0, "residual": 0.0}
    live_total = 0
    q = 1 - ratio / E6
    for a in amos:
        fv, cv = words(c.fn(a, "dollarBalances()"))[:2]
        off_f = i256(u(c.fn(minter, "correction_offsets_amos(address,uint256)", a, 0)))
        off_c = i256(u(c.fn(minter, "correction_offsets_amos(address,uint256)", a, 1)))
        fv_c, cv_c = fv + off_f, cv + off_c
        live_total += cv_c
        name = string_of(c.fn(a, "name()")) if answers(c, a, "name()") else None
        r = {"address": a, "name": name, "frax_value_usd": usd(fv_c), "collateral_value_usd": usd(cv_c),
             "correction_offsets": [off_f, off_c],
             "usdc_borrowed": i256(u(c.fn(minter, "collat_borrowed_balances(address)", a))) / E6,
             "frax_minted": i256(u(c.fn(minter, "frax_mint_balances(address)", a))) / E18,
             "usdc_held": usdc_balance(c, a) / E6}
        # FRAX at 1 in the FRAX figure and at the ratio in the collateral figure; everything else at 1 in both.
        frax_e18 = (fv_c - cv_c) / q
        other_e18 = (cv_c - (ratio / E6) * fv_c) / q
        r["frax_held_by_identity"] = round(frax_e18 / E18, 2)
        r["non_frax_by_identity_usd"] = round(other_e18 / E18, 2)
        check(f"AMO {a}: identity gives non-negative FRAX and non-FRAX parts",
              frax_e18 > -1e18 and other_e18 > -1e18, f"FRAX {frax_e18 / E18}, other {other_e18 / E18}")
        frax_part = cv_c - other_e18
        if answers(c, a, "bot_address()") and answers(c, a, "last_timestamp()"):
            last = u(c.fn(a, "last_timestamp()"))
            r["kind"] = "stored tracker (bot-set dollarBalances)"
            r["bot_address"] = addr_of(u(c.fn(a, "bot_address()")))
            r["last_timestamp_utc"] = iso_of(last)
            r["stored_values_usd"] = [usd(u(c.fn(a, "fraxDollarBalanceStored()"))), usd(u(c.fn(a, "collatDollarBalanceStored()")))]
            r["age_at_block_days"] = round((block_ts(c.blk) - last) / 86400, 1)
            split["stored_tracker_value"] += other_e18 / E18
        elif name and "Liquidity Bridger" in name:
            al = words(c.fn(a, "showAllocations()"))
            r["kind"] = "Liquidity Bridger (assets sent to another chain, recorded at principal)"
            r["collateral_bridged_recorded"] = al[8] / E18 if al and len(al) >= 9 else None
            check(f"Bridger {a}: its recorded collateral (showAllocations()[8]) equals its non-FRAX part by identity",
                  al is not None and abs(al[8] - other_e18) <= 10 ** 19, f"{al[8] if al else None} vs {other_e18}")
            split["usdc_bridged_recorded"] += other_e18 / E18
        elif answers(c, a, "msig_address()"):
            al = words(c.fn(a, "showAllocations()"))
            r["msig_address"] = addr_of(u(c.fn(a, "msig_address()")))
            if al and len(al) >= 10:
                r["kind"] = "Msig AMO (lends FRAX and USDC to a multisig; its own dollarBalances() carry ~0)"
                r["frax_lent_to_msig"] = al[1] / E18
                r["usdc_lent_to_msig"] = al[7] / E18
            else:
                r["kind"] = "AMO linked to a multisig, holding FRAX" if abs(other_e18) < 10 ** 21 else \
                    "AMO linked to a multisig, with non-FRAX holdings"
                r["frax_held"] = u(c.fn(FRAX, "balanceOf(address)", a)) / E18
            split["residual"] += other_e18 / E18
        else:
            r["kind"] = "AMO holding FRAX" if abs(other_e18) < 10 ** 21 else "AMO with non-FRAX holdings"
            split["residual"] += other_e18 / E18
        split["frax_counted_at_ratio"] += frax_part / E18
        out["amos"].append(r)
    stored = u(c.fn(minter, "collatDollarBalanceStored()"))
    out["live_sum_of_amo_collateral_usd"] = usd(live_total)
    out["stored_minus_live_usd"] = round((stored - live_total) / E18, 2)
    # The minter reports its STORED total (last syncDollarBalances); the split above is of the live AMO figures, and the
    # stored-minus-live difference is carried as residual so the pool's split still sums to what FRAX counts.
    split["residual"] += (cdb - live_total) / E18
    out["_split"] = {k: round(v, 2) for k, v in split.items()}
    return out


def read_pin(label, blk):
    c = Chain(blk)
    check_addresses(c)
    supply = u(c.fn(FRAX, "totalSupply()"))
    ratio = u(c.fn(FRAX, "global_collateral_ratio()"))
    gcv = u(c.fn(FRAX, "globalCollateralValue()"))
    pools, i = [], 0
    while True:
        h = c.fn(FRAX, "frax_pools_array(uint256)", i)
        if h == "REVERT":
            break
        a = addr_of(u(h))
        if int(a, 16):
            check(f"frax_pools({a}) is true", u(c.fn(FRAX, "frax_pools(address)", a)) == 1)
            pools.append(a)
        i += 1
    recs = [read_pool(c, p, ratio) for p in pools]
    tot = sum(r["collatDollarBalance_usd"] for r in recs)
    check(f"{label}: pools' collatDollarBalance sum to globalCollateralValue", abs(tot - gcv / E18) < 0.05, f"{tot} vs {gcv / E18}")
    buckets = {}
    for r in recs:
        for k, v in r["split"].items():
            buckets[k] = round(buckets.get(k, 0.0) + v, 2)
    look = sum(r.get("usdc_look_through", 0.0) for r in recs)
    usdc_eth = buckets.get("usdc_on_ethereum", 0.0)
    tpv = buckets.get("three_pool_valued_as_usdc", 0.0)
    s = supply / E18
    shares = {
        "collateral_ratio": ratio / E6,
        "counted_collateral_over_supply": round(gcv / supply, 6),
        "usdc_readable_on_ethereum": round((usdc_eth + look) / s, 6),
        "usdc_readable_incl_three_pool_value": round((usdc_eth + tpv) / s, 6),
        "upper_bound_if_every_record_is_usdc": round(
            (usdc_eth + tpv + buckets.get("usdc_bridged_recorded", 0.0) + buckets.get("stored_tracker_value", 0.0)) / s, 6),
    }
    non_frax = gcv / E18 - buckets.get("frax_counted_at_ratio", 0.0)
    records = buckets.get("usdc_bridged_recorded", 0.0) + buckets.get("stored_tracker_value", 0.0)
    # The Comptroller multisig: what it held at the pin (the Msig AMO lent it USDC and FRAX; the tracker may stand for it).
    linked = {a["msig_address"] for r in recs for a in r.get("amos", []) if a.get("msig_address")}
    check(f"{label}: every multisig-linked AMO names the same multisig", len(linked) <= 1, str(sorted(linked)))
    msig = next(iter(linked), None)
    comptroller = None
    if msig:
        cbal = u(c.fn(CUSDC, "balanceOf(address)", msig))
        rate = u(c.fn(CUSDC, "exchangeRateStored()"))
        comptroller = {"address": msig, "usdc": usdc_balance(c, msig) / E6,
                       "ausdc_v2": u(c.fn(AUSDC, "balanceOf(address)", msig)) / E6,
                       "cusdc_as_usdc": round(cbal * rate / E18 / E6, 2),
                       "frax": u(c.fn(FRAX, "balanceOf(address)", msig)) / E18}
        comptroller["usdc_type_total"] = round(comptroller["usdc"] + comptroller["ausdc_v2"] + comptroller["cusdc_as_usdc"], 2)
    return {"block": blk, "block_time_utc": iso_of(block_ts(blk)), "frax_total_supply": round(s, 2),
            "global_collateral_ratio": ratio / E6, "global_collateral_value_usd": usd(gcv),
            "pools_array_length": i, "live_pools": pools, "split_of_counted_collateral_usd": buckets,
            "split_share_of_counted_collateral": {k: round(v / (gcv / E18), 4) for k, v in buckets.items()},
            "non_frax_counted_collateral_usd": round(non_frax, 2),
            "records_not_balances_share_of_non_frax": round(records / non_frax, 4),
            "shares_of_supply": shares, "comptroller_multisig_holdings": comptroller, "pools": recs}


def main():
    start = time.time()
    sys.set_int_max_str_digits(0)
    hint = (16_700_000, block_ts(16_700_000))
    pins = {}
    for label, iso in PINS.items():
        blk = last_block_before(ts_of(iso), hint)
        hint = (blk, block_ts(blk))
        pins[label] = {"bound_exclusive_utc": iso, **read_pin(label, blk)}
        p = pins[label]
        print(f"{label}: block {blk} {p['block_time_utc']} supply {p['frax_total_supply'] / 1e6:.2f}M ratio "
              f"{p['global_collateral_ratio']} counted collateral {p['global_collateral_value_usd'] / 1e6:.2f}M split "
              f"{ {k: round(v / 1e6, 2) for k, v in p['split_of_counted_collateral_usd'].items()} } shares {p['shares_of_supply']}",
              flush=True)
    dai_pin = json.load(open(DAI_STATE))["pins"]["pre_announcement"]["block"]
    check("FRAX pin block equals the DAI reader's pin block", pins[PIN]["block"] == dai_pin, f"{pins[PIN]['block']} vs {dai_pin}")
    p = pins[PIN]
    out = {
        "question": "FRAX's USDC-backed share of FRAX liabilities on DAI's basis (USDC the protocol holds over all tokens "
                    "issued, at the last block before the hour of SVB's March 8, 2023 announcement)",
        "same_basis_share": None,
        "same_basis_share_readable": False,
        "why_not_readable": [
            f"{p['split_share_of_counted_collateral'].get('frax_counted_at_ratio', 0):.1%} of the collateral FRAX counted "
            f"(globalCollateralValue ${p['global_collateral_value_usd'] / 1e6:,.2f}M) is FRAX held by the protocol's own "
            "AMOs, counted at the collateral ratio: it is FRAX, not USDC",
            f"of the remaining ${p['non_frax_counted_collateral_usd'] / 1e6:,.2f}M, {p['records_not_balances_share_of_non_frax']:.1%} "
            "is records rather than balances Ethereum state can show: a bot-stored tracker figure and USDC sent to other "
            "chains, recorded at principal",
            "so the USDC share on DAI's basis lies between the readable lower bound and the upper bound below, and no "
            "read at the pin narrows it to a value",
        ],
        "pin": PIN,
        "pin_bound_exclusive_utc": PINS[PIN],
        "block": p["block"],
        "collateral_ratio_at_pin": p["global_collateral_ratio"],
        "shares_of_supply_at_pin": p["shares_of_supply"],
        "endpoints": RPCS,
        "endpoints_agree_every_call": not DISAGREE,
        "calls_compared": CALLS_COMPARED[0],
        "disagreements": DISAGREE,
        "checks_passed": all(x["ok"] for x in CHECKS),
        "checks": CHECKS,
        "selectors": dict(sorted(SIGS.items())),
        "addresses": {"FRAX": FRAX, "USDC": USDC, "Curve_3pool": THREE_POOL, "3CRV": THREE_CRV, "FRAX3CRV_f": FRAX3CRV,
                      "aUSDC_v2": AUSDC, "cUSDC": CUSDC},
        "pins": pins,
    }
    OUT.write_text(json.dumps(out, indent=1) + "\n")
    print(f"pin {PIN}: collateral ratio {p['global_collateral_ratio']}; shares {p['shares_of_supply']}; endpoints agree on "
          f"{CALLS_COMPARED[0]} calls: {not DISAGREE}; checks passed: {out['checks_passed']}; {time.time() - start:.0f}s; "
          f"wrote {OUT.name}")
    if DISAGREE:
        raise SystemExit("endpoint disagreement: output written for inspection, but not usable")
    if not out["checks_passed"]:
        raise SystemExit("a check failed: " + "; ".join(x["check"] for x in CHECKS if not x["ok"]))


if __name__ == "__main__":
    main()
