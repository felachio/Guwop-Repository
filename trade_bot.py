"""Trend-following bot for US stocks/ETFs. PAPER (fake money) trading only.

Rule: hold SYMBOL while its close is above its 200-day average, else hold cash.

Setup:   pip install alpaca-py
         set environment variables ALPACA_KEY and ALPACA_SECRET (paper keys)
Usage:   python trade_bot.py backtest
         python trade_bot.py trade      (run once each day after market close)
"""
import os
import sys
from datetime import datetime, timedelta, timezone

SYMBOL = "SPY"
WINDOW = 200       # days in the moving average
ALLOCATION = 0.95  # share of the account to invest
COST = 0.0005      # assumed slippage per buy or sell (0.05%)


def wants_to_hold(closes):
    return closes[-1] > sum(closes[-WINDOW:]) / WINDOW


def get_bars():
    from alpaca.data.enums import Adjustment, DataFeed
    from alpaca.data.historical import StockHistoricalDataClient
    from alpaca.data.requests import StockBarsRequest
    from alpaca.data.timeframe import TimeFrame

    client = StockHistoricalDataClient(os.environ["ALPACA_KEY"], os.environ["ALPACA_SECRET"])
    request = StockBarsRequest(
        symbol_or_symbols=SYMBOL, timeframe=TimeFrame.Day,
        start=datetime(2016, 1, 1, tzinfo=timezone.utc),
        end=datetime.now(timezone.utc) - timedelta(minutes=16),  # free-plan delay
        adjustment=Adjustment.ALL, feed=DataFeed.SIP)
    return client.get_stock_bars(request).data[SYMBOL]


def backtest(opens, closes):
    """Signal at each close, fill at the next day's open."""
    if len(closes) < WINDOW + 2:
        raise SystemExit("Not enough price history.")
    cash, shares, entry, peak, worst = 10_000.0, 0.0, 0.0, 10_000.0, 0.0
    trades = []
    for i in range(WINDOW, len(closes)):
        hold = wants_to_hold(closes[:i])
        if hold and not shares:
            entry = opens[i] * (1 + COST)
            shares = cash * ALLOCATION / entry
            cash -= shares * entry
        elif not hold and shares:
            price = opens[i] * (1 - COST)
            cash += shares * price
            trades.append(price / entry - 1)
            shares = 0.0
        value = cash + shares * closes[i]
        peak = max(peak, value)
        worst = min(worst, value / peak - 1)
    value = cash + shares * closes[-1]
    held_peak, held_worst = 0.0, 0.0
    for c in closes[WINDOW:]:
        held_peak = max(held_peak, c)
        held_worst = min(held_worst, c / held_peak - 1)
    return {
        "bot_return": value / 10_000 - 1,
        "buy_and_hold_return": closes[-1] / opens[WINDOW] - 1,
        "bot_worst_drop": worst,
        "buy_and_hold_worst_drop": held_worst,
        "closed_trades": len(trades),
        "winning_trades": sum(t > 0 for t in trades),
    }


def trade():
    from alpaca.trading.client import TradingClient
    from alpaca.trading.enums import OrderSide, TimeInForce
    from alpaca.trading.requests import MarketOrderRequest

    client = TradingClient(os.environ["ALPACA_KEY"], os.environ["ALPACA_SECRET"], paper=True)
    if client.get_clock().is_open:
        raise SystemExit("Market is open. Run this after the close.")
    if client.get_orders():  # defaults to open orders
        raise SystemExit("An order is already waiting. Doing nothing.")

    bars = get_bars()
    if datetime.now(timezone.utc) - bars[-1].timestamp > timedelta(days=5):
        raise SystemExit("Price data is stale. Doing nothing.")
    closes = [b.close for b in bars]
    hold = wants_to_hold(closes)
    held = any(p.symbol == SYMBOL for p in client.get_all_positions())

    if hold and not held:
        qty = int(float(client.get_account().equity) * ALLOCATION / closes[-1])
        if qty < 1:
            raise SystemExit("Account too small to buy one share.")
        client.submit_order(MarketOrderRequest(
            symbol=SYMBOL, qty=qty, side=OrderSide.BUY, time_in_force=TimeInForce.DAY))
        print(f"BUY {qty} {SYMBOL} queued for next open")
    elif not hold and held:
        client.close_position(SYMBOL)
        print(f"SELL all {SYMBOL} queued for next open")
    else:
        print("No change:", "holding" if held else "in cash")


if __name__ == "__main__":
    command = sys.argv[1] if len(sys.argv) > 1 else ""
    if command == "backtest":
        bars = get_bars()
        result = backtest([b.open for b in bars], [b.close for b in bars])
        print(f"{SYMBOL}: {bars[WINDOW].timestamp:%Y-%m-%d} to {bars[-1].timestamp:%Y-%m-%d}")
        for name, v in result.items():
            print(f"{name:26}{v:.1%}" if isinstance(v, float) else f"{name:26}{v}")
    elif command == "trade":
        trade()
    else:
        print(__doc__)
