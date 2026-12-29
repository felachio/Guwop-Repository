# Trade bot

Trend-following bots for an Alpaca **paper** (fake money) account. No profit is guaranteed.

| File | Market | Rule | Position size | Assumed cost per side |
|---|---|---|---|---|
| `trade_bot.py` | SPY | hold above 200-day average | 95% | 0.05% |
| `crypto_bot.py` | BTC/USD (current choice) | hold above 100-day average | 25% | 0.3% |

## Setup
1. `pip install alpaca-py`
2. Set `ALPACA_KEY` and `ALPACA_SECRET` (paper keys) as environment variables. Never commit them.
3. `python crypto_bot.py backtest`
4. `python crypto_bot.py trade` once a day (stock bot: after market close).

## Status
- Backtest logic run on made-up prices only. The crypto test lost about 5% (14 of 48 closed trades won).
- Live Alpaca connection is untested.

## Ponytail (optional, for Claude Code)
Send separately:

    /plugin marketplace add DietrichGebert/ponytail
    /plugin install ponytail@ponytail

Needs Node.js. Third-party code: review it first.
