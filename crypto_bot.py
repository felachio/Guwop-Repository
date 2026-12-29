"""Trend-following bot for crypto. PAPER (fake money) trading only.

Rule: hold SYMBOL while its close is above its 100-day average, else hold cash.

Setup:   pip install alpaca-py
         set environment variables ALPACA_KEY and ALPACA_SECRET (paper keys)
Usage:   python crypto_bot.py backtest
         python crypto_bot.py trade      (run once a day; crypto never closes)
"""
import os
import sys
from datetime import datetime, timedelta, timezone

SYMBOL = "BTC/USD"
WINDOW = 100       # days in the moving average
ALLOCATION = 0.25  # share of the account to invest
COST = 0.003       # assumed fee + slippage per buy or sell (0.3%)


def wants_to_hold(closes):
    return closes[-1] > sum(closes[-WINDOW:]) / WINDOW


def get_bars():
    """Completed daily bars only."""
    from alpaca.data.historical import CryptoHistoricalDataClient
    from alpaca.data.requests import CryptoBarsRequest
    from alpaca.data.timeframe import TimeFrame

    request = CryptoBarsRequest(
        symbol_or_symbols=SYMBOL, timeframe=TimeFrame.Day,
        start=datetime(2021, 1, 1, tzinfo=timezone.utc))
    bars = CryptoHistoricalDataClient().get_crypto_bars(request).data[SYMBOL]
    now = datetime.now(timezone.utc)
    return [b for b in bars if b.timestamp + timedelta(days=1) <= now]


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
    if client.get_orders():  # defaults to open orders
        raise SystemExit("An order is already waiting. Doing nothing.")

    bars = get_bars()
    if datetime.now(timezone.utc) - bars[-1].timestamp > timedelta(days=3):
        raise SystemExit("Price data is stale. Doing nothing.")
    closes = [b.close for b in bars]
    hold = wants_to_hold(closes)
    held = any(p.symbol == SYMBOL.replace("/", "") for p in client.get_all_positions())

    if hold and not held:
        account = client.get_account()
        dollars = round(min(float(account.equity) * ALLOCATION,
                            float(account.non_marginable_buying_power)), 2)
        if dollars < 10:
            raise SystemExit("Not enough cash to buy.")
        client.submit_order(MarketOrderRequest(
            symbol=SYMBOL, notional=dollars, side=OrderSide.BUY, time_in_force=TimeInForce.GTC))
        print(f"BUY ${dollars} of {SYMBOL}")
    elif not hold and held:
        client.close_position(SYMBOL.replace("/", ""))
        print(f"SELL all {SYMBOL}")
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
