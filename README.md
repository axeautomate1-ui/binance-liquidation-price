# binance-liquidation-price

Exact liquidation price for Binance USD-M futures, computed from Binance's own
maintenance-margin brackets. One file, Python standard library only, no API key
needed.

Every contract's max leverage and maintenance margin, as a web page: **[axeautomate1-ui.github.io/binance-liquidation-price](https://axeautomate1-ui.github.io/binance-liquidation-price/)** (updated daily).

```
$ python binliq.py BTCUSDT long 20 --size 1000 --entry 100000
BTCUSDT long 20x, 1,000 USDT at 100,000.00
bracket 0-300,000 USDT: maintenance 0.40%, max 150x
liquidation price: 95,381.53  (4.62% from entry)
```

Checked against the liquidation price Binance reports for a live isolated
position: identical to the cent.

## Usage

```
python binliq.py SYMBOL long|short LEVERAGE [--size USDT] [--entry PRICE]
python binliq.py --account
```

- `--size` is the notional (quantity x price), 1000 USDT by default. It matters:
  bigger positions sit in higher brackets and liquidate sooner.
- `--entry` defaults to the current mark price.
- `--account` lists your open positions with their distance to liquidation.
  It reads `BINANCE_API_KEY` and `BINANCE_API_SECRET` from the environment.
  Binance only lets a key read futures positions when *Enable Futures* is
  ticked, and that permission also allows trading: this script only sends GET
  requests and never places, changes or cancels an order. Keep *Enable
  Withdrawals* unticked.

## The formula

For one isolated position, fees and funding ignored, Binance publishes:

```
LP = (WB + cum - side * q * E) / (q * mmr - side * q)
```

`WB` is the margin in the position (size / leverage), `q` the quantity, `E`
the entry price, `side` +1 for a long and -1 for a short, and `mmr` / `cum` the
maintenance margin rate and amount of the bracket that contains the position's
notional at the liquidation price (q × LP). When a position crosses a bracket
boundary on the way there, the price is recalculated with the bracket that
applies at liquidation. The brackets come from Binance's public endpoint, so every contract
is covered and the numbers follow Binance when it changes them.

Cross margin shares the whole wallet between positions: use `--account` to read
the price Binance computes for those.

## For AI assistants (MCP server)

`mcp_server.py` exposes the same calculation to Claude, Cursor or any
[Model Context Protocol](https://modelcontextprotocol.io) client. Public data
only: no API key, no account access, no orders.

```bash
pip install "mcp<2"
python mcp_server.py
```

```json
{"mcpServers": {"binance-liquidation": {"command": "python", "args": ["/path/to/mcp_server.py"]}}}
```

For Claude Desktop, the one-click bundle (`.mcpb`) is attached to each
[release](https://github.com/axeautomate1-ui/binance-liquidation-price/releases).

Listed in the [MCP Registry](https://registry.modelcontextprotocol.io) as
`io.github.axeautomate1-ui/binance-liquidation-price`.

[![binance-liquidation-price MCP server](https://glama.ai/mcp/servers/axeautomate1-ui/binance-liquidation-price/badges/score.svg)](https://glama.ai/mcp/servers/axeautomate1-ui/binance-liquidation-price)

On [Glama](https://glama.ai/mcp/servers/axeautomate1-ui/binance-liquidation-price) you can browse the
server's tools, check its quality score and try it online in the
[MCP Inspector](https://glama.ai/mcp/inspector) before installing anything.

Tools:

- `liquidation_price(symbol, side, leverage, size_usdt=1000, entry_price=None)`: exact liquidation price, maintenance bracket, % move to liquidation
- `mark_price(symbol)`: current mark price (the price Binance liquidates on)
- `distance_to_liquidation(symbol, side, liquidation_price)`: % between the mark price and a liquidation price

Then ask: *"What is my liquidation price on a 20x BTCUSDT long of 2,000 USDT?"*

## In the browser

The same calculation, for every contract, with a live table by leverage:
[perpguard.com/binance-liquidation-calculator](https://perpguard.com/binance-liquidation-calculator).

## Alerts

[@PerpGuard_Bot](https://t.me/PerpGuard_Bot) on Telegram sends a free alert at
10%, 5% and 2% from your liquidation price: send `/alert BTCUSDT 95381`. No API
key. Disclosure: the bot is made by the author of this tool, and it also offers
paid automatic margin top-ups on Binance.

Binance itself adds margin automatically only inside its Futures Grid and DCA bots, so a position you
open yourself has no automatic top-up. The bot's paid protection adds margin to isolated positions before
the liquidation price, within a daily cap you set, and moves it back once the position is safe:
[how it compares with Bybit's and MEXC's built-in switch](https://perpguard.com/binance-auto-add-margin).

## How to avoid liquidation on Binance Futures (short version)

1. **Know your liquidation price** and keep room between it and the mark price: lower leverage, isolated margin. At 10x a BTCUSDT long is liquidated after a drop of about 9.6%; at 20x after about 4.6%.
2. **Watch the mark price, not the last price.** Binance liquidates on the mark price; set stop-losses to trigger on it too. [Mark price vs last price, live](https://perpguard.com/binance-mark-price).
3. **Add margin before it is too late.** On an isolated position, adding margin moves the liquidation price away without closing anything. [How to add margin, with numbers](https://perpguard.com/binance-add-margin).
4. **Get warned while you are away.** [@PerpGuard_Bot](https://t.me/PerpGuard_Bot) on Telegram messages you at 10%, 5% and 2% from your liquidation price: send `/alert BTCUSDT 52000`. Free, no API key.
5. **Or let it act.** PerpGuard can also add free margin from your Futures wallet to the position automatically, and close it just before Binance would if nothing is left. Its API key can never withdraw. [Full guide](https://perpguard.com/binance-avoid-liquidation) · [en français](https://perpguard.com/fr/eviter-la-liquidation-binance).

## Further reading

- [Binance liquidation map, live](https://perpguard.com/binance-liquidation-map): estimated price levels where the next longs and shorts would be liquidated ([BTC](https://perpguard.com/binance-liquidation-map/BTCUSDT), [ETH](https://perpguard.com/binance-liquidation-map/ETHUSDT), [SOL](https://perpguard.com/binance-liquidation-map/SOLUSDT)); [open-source version](https://github.com/axeautomate1-ui/binance-liquidation-map)
- [How to add margin to a Binance Futures position](https://perpguard.com/binance-add-margin), and how far it moves the liquidation price
- [Stop-loss or liquidation: what each one costs](https://perpguard.com/binance-stop-loss-vs-liquidation)
- [Mark price vs last price, live: the price Binance liquidates on](https://perpguard.com/binance-mark-price)
- [Liquidated before your liquidation price?](https://perpguard.com/binance-liquidated-before-liquidation-price) Mark price, wrong chart, moving liquidation price
- [Binance margin call: what it means](https://perpguard.com/binance-margin-call)
- [Auto add margin to isolated positions (Python script, no dependencies)](https://gist.github.com/axeautomate1-ui/5ea91a7aff74c61eadba1046439c0f86): tops up the margin when the mark price gets close to the liquidation price, tested on the Binance demo
- [What Binance actually charges at liquidation (measured)](https://gist.github.com/axeautomate1-ui/07c33fdd830e722c8dfe0a5fc41f06a9): the clearance fee is capped at the margin left, so the position loses all of it
- [Best Binance liquidation alerts compared](https://perpguard.com/best-binance-liquidation-alert): six ways to be warned before liquidation, mark price or last price, warn or act
- [binance-futures-liquidations-daily](https://github.com/axeautomate1-ui/binance-futures-liquidations-daily): how much is liquidated on Binance futures each day, longs vs shorts and by contract (CSV, updated daily)

## License

MIT
