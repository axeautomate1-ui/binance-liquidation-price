#!/usr/bin/env python3
"""Exact liquidation price for Binance USD-M futures, from Binance's own
maintenance-margin brackets. Standard library only.

    python binliq.py BTCUSDT long 20 --size 1000
    python binliq.py ETHUSDT short 50 --size 25000 --entry 1650
    python binliq.py --account          # your open positions (key with Enable Futures)

Formula (isolated margin, one position, fees and funding ignored), as
published by Binance:

    LP = (WB + cum - side * q * E) / (q * mmr - side * q)

with WB the wallet balance of the position (size / leverage), q the
quantity, E the entry price, side +1 for long and -1 for short, and mmr / cum
the maintenance margin rate and amount of the bracket that contains the
position's notional at the liquidation price (q * LP), recalculated when the
position crosses a bracket boundary on the way there. Checked against the liquidation price Binance reports
for a live isolated position: identical to the cent.

--account reads BINANCE_API_KEY and BINANCE_API_SECRET from the environment.
Binance only lets a key read futures positions when Enable Futures is ticked,
and that permission also allows trading. This script only sends GET requests:
it never places, changes or cancels an order. Untick Enable Withdrawals.
"""

from __future__ import annotations

import argparse
import hashlib
import hmac
import json
import os
import sys
import time
import urllib.parse
import urllib.request

FAPI = "https://fapi.binance.com"
BRACKETS = "https://www.binance.com/bapi/futures/v1/friendly/future/common/brackets"
ALERT_BOT = "https://t.me/PerpGuard_Bot"


def _get(url: str, data: bytes | None = None, headers: dict | None = None):
    req = urllib.request.Request(url, data=data, headers={
        "User-Agent": "binliq/1.0", **(headers or {})})
    with urllib.request.urlopen(req, timeout=20) as r:
        return json.loads(r.read().decode())


def brackets() -> dict[str, list[tuple[float, float, float, float, int]]]:
    """{symbol: [(floor, cap, mmr, cum, max_leverage), ...]}, public, no key."""
    raw = _get(BRACKETS, data=b"{}", headers={"Content-Type": "application/json",
                                             "clienttype": "web"})
    table = {}
    for entry in raw["data"]["brackets"]:
        table[entry["symbol"]] = [
            (float(b["bracketNotionalFloor"]), float(b["bracketNotionalCap"]),
             float(b["bracketMaintenanceMarginRate"]), float(b["cumFastMaintenanceAmount"]),
             int(b.get("maxOpenPosLeverage") or 0))
            for b in sorted(entry["riskBrackets"], key=lambda b: b["bracketSeq"])]
    return table


def bracket_for(rows, notional: float):
    for row in rows:
        if row[0] <= notional < row[1]:
            return row
    return rows[-1]


def liquidation_price(rows, entry: float, leverage: float, notional: float,
                      side: int) -> float | None:
    """None when the position cannot be liquidated (long at 1x) or would be
    liquidated at once (leverage above what the bracket allows)."""
    # The bracket that applies is the one of the notional AT the liquidation
    # price (quantity x LP), not at entry: recompute until it stops changing.
    row = bracket_for(rows, notional)
    lp = 0.0
    for _ in range(len(rows) + 1):
        _, _, mmr, cum, _ = row
        lp = (entry * (1 - 1 / leverage - cum / notional) / (1 - mmr) if side > 0
              else entry * (1 + 1 / leverage + cum / notional) / (1 + mmr))
        if lp <= 0:
            break
        nxt = bracket_for(rows, notional * lp / entry)
        if nxt == row:
            break
        row = nxt
    if side > 0:
        return lp if 0 < lp < entry else None
    return lp if lp > entry else None


def mark_price(symbol: str) -> float:
    return float(_get(f"{FAPI}/fapi/v1/premiumIndex?symbol={symbol}")["markPrice"])


def _signed(path: str, key: str, secret: str):
    query = urllib.parse.urlencode({"timestamp": int(time.time() * 1000),
                                    "recvWindow": 10000})
    sig = hmac.new(secret.encode(), query.encode(), hashlib.sha256).hexdigest()
    return _get(f"{FAPI}{path}?{query}&signature={sig}", headers={"X-MBX-APIKEY": key})


def fmt(x: float) -> str:
    return f"{x:,.2f}" if x >= 100 else f"{x:,.4f}" if x >= 1 else f"{x:.6g}"


def account() -> int:
    key, secret = os.environ.get("BINANCE_API_KEY"), os.environ.get("BINANCE_API_SECRET")
    if not key or not secret:
        print("Set BINANCE_API_KEY and BINANCE_API_SECRET (Enable Futures is needed to read positions; this script only reads).")
        return 2
    positions = [p for p in _signed("/fapi/v2/positionRisk", key, secret)
                 if float(p["positionAmt"]) != 0]
    if not positions:
        print("No open position.")
        return 0
    print(f"{'contract':<14}{'side':<7}{'mode':<10}{'mark':>14}{'liquidation':>14}{'distance':>10}")
    for p in positions:
        amt, mark, liq = float(p["positionAmt"]), float(p["markPrice"]), float(p["liquidationPrice"])
        side = "long" if amt > 0 else "short"
        dist = (mark - liq) / mark if amt > 0 else (liq - mark) / mark
        shown = f"{dist * 100:.2f}%" if liq > 0 else "none"
        print(f"{p['symbol']:<14}{side:<7}{p['marginType']:<10}{fmt(mark):>14}"
              f"{fmt(liq) if liq > 0 else '-':>14}{shown:>10}")
    print(f"\nFree Telegram alert before any of these is reached: {ALERT_BOT}")
    return 0


def main() -> int:
    ap = argparse.ArgumentParser(description="Binance USD-M liquidation price")
    ap.add_argument("symbol", nargs="?", help="e.g. BTCUSDT")
    ap.add_argument("side", nargs="?", choices=("long", "short"))
    ap.add_argument("leverage", nargs="?", type=float)
    ap.add_argument("--size", type=float, default=1000.0, help="notional in USDT (default 1000)")
    ap.add_argument("--entry", type=float, help="entry price (default: current mark price)")
    ap.add_argument("--account", action="store_true", help="your open positions (needs a key with Enable Futures; read only)")
    a = ap.parse_args()
    if a.account:
        return account()
    if not (a.symbol and a.side and a.leverage):
        ap.print_help()
        return 2
    symbol = a.symbol.upper()
    rows = brackets().get(symbol)
    if not rows:
        print(f"Unknown contract: {symbol}")
        return 2
    entry = a.entry or mark_price(symbol)
    side = 1 if a.side == "long" else -1
    lp = liquidation_price(rows, entry, a.leverage, a.size, side)
    floor, cap, mmr, _, max_lev = bracket_for(rows, a.size)
    print(f"{symbol} {a.side} {a.leverage:g}x, {a.size:,.0f} USDT at {fmt(entry)}")
    print(f"bracket {floor:,.0f}-{cap:,.0f} USDT: maintenance {mmr * 100:.2f}%, max {max_lev}x")
    if lp:
        f2, c2, m2, _, _ = bracket_for(rows, a.size * lp / entry)
        if (f2, c2) != (floor, cap):
            print(f"at liquidation the notional is {a.size * lp / entry:,.0f} USDT: "
                  f"bracket {f2:,.0f}-{c2:,.0f} USDT, maintenance {m2 * 100:.2f}% (used)")
    if max_lev and a.leverage > max_lev:
        print(f"warning: Binance allows at most {max_lev}x at this size; it would refuse this order")
    if lp is None:
        print("liquidation price: none" if side > 0 and a.leverage <= 1 else
              "liquidated at once: leverage above what this size allows")
        return 0
    print(f"liquidation price: {fmt(lp)}  ({abs(lp / entry - 1) * 100:.2f}% from entry)")
    print(f"\nGet a free Telegram alert before it gets there: {ALERT_BOT}"
          f" (send /alert {symbol} {lp:.6g})")
    return 0


if __name__ == "__main__":
    sys.exit(main())
