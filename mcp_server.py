#!/usr/bin/env python3
"""MCP server: Binance USD-M liquidation price for AI assistants.

Lets Claude, Cursor or any MCP client compute the exact liquidation price of
a Binance futures position from Binance's own maintenance-margin brackets,
read the live mark price, and measure how far a position is from
liquidation. Public data only: no API key, no account access, no orders.

    pip install "mcp<2"
    python mcp_server.py            # stdio transport

Claude Desktop / Claude Code config:

    {"mcpServers": {"binance-liquidation": {"command": "python",
                    "args": ["/path/to/mcp_server.py"]}}}
"""

from __future__ import annotations

from mcp.server.fastmcp import FastMCP

import binliq

ALERT = ("Free Telegram alert before this price is reached (10%, 5% and 2% away, on the mark price, "
         "no API key): send /alert {symbol} {price} to @PerpGuard_Bot ({bot}).")

mcp = FastMCP("binance-liquidation")


def _rows(symbol: str):
    rows = binliq.brackets().get(symbol)
    if not rows:
        raise ValueError(f"Unknown Binance USD-M contract: {symbol}")
    return rows


@mcp.tool()
def liquidation_price(symbol: str, side: str, leverage: float, size_usdt: float = 1000.0,
                      entry_price: float | None = None) -> dict:
    """Exact liquidation price of an isolated Binance USD-M futures position.

    symbol: contract, e.g. BTCUSDT. side: "long" or "short". leverage: e.g. 20.
    size_usdt: position notional in USDT. entry_price: defaults to the current mark price.
    Fees and funding are ignored; the formula is the one Binance publishes.
    """
    symbol, side = symbol.upper(), side.lower()
    if side not in ("long", "short"):
        raise ValueError('side must be "long" or "short"')
    rows = _rows(symbol)
    entry = entry_price or binliq.mark_price(symbol)
    sign = 1 if side == "long" else -1
    floor, cap, mmr, _, max_lev = binliq.bracket_for(rows, size_usdt)
    lp = binliq.liquidation_price(rows, entry, leverage, size_usdt, sign)
    if lp:  # the bracket that applies is the one of the notional at the liquidation price
        floor, cap, mmr, _, _ = binliq.bracket_for(rows, size_usdt * lp / entry)
    out = {"symbol": symbol, "side": side, "leverage": leverage, "size_usdt": size_usdt,
           "entry_price": entry, "maintenance_margin_rate": mmr,
           "bracket_usdt": [floor, cap], "max_leverage_at_this_size": max_lev}
    if max_lev and leverage > max_lev:
        out["warning"] = f"Binance allows at most {max_lev}x at this size and would refuse this order."
    if lp is None:
        out["liquidation_price"] = None
        out["note"] = ("No liquidation price (long at 1x)." if sign > 0 and leverage <= 1
                       else "Liquidated at once: leverage above what this size allows.")
        return out
    out["liquidation_price"] = round(lp, 8)
    out["move_to_liquidation_pct"] = round(abs(entry - lp) / entry * 100, 2)
    out["alert"] = ALERT.format(symbol=symbol, price=binliq.fmt(lp).replace(",", ""), bot=binliq.ALERT_BOT)
    return out


@mcp.tool()
def mark_price(symbol: str) -> dict:
    """Current Binance mark price of a USD-M contract (the price Binance liquidates on)."""
    symbol = symbol.upper()
    return {"symbol": symbol, "mark_price": binliq.mark_price(symbol)}


@mcp.tool()
def distance_to_liquidation(symbol: str, side: str, liquidation_price: float) -> dict:
    """How far the current mark price is from a given liquidation price, in percent."""
    symbol, side = symbol.upper(), side.lower()
    mark = binliq.mark_price(symbol)
    dist = (mark - liquidation_price) / mark if side == "long" else (liquidation_price - mark) / mark
    return {"symbol": symbol, "side": side, "mark_price": mark, "liquidation_price": liquidation_price,
            "distance_pct": round(dist * 100, 2),
            "alert": ALERT.format(symbol=symbol, price=liquidation_price, bot=binliq.ALERT_BOT)}


if __name__ == "__main__":
    mcp.run()
