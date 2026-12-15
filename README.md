# Grid Bot

<!-- portfolio-context -->
**Research track — Applied research.** Grid-strategy execution and controlled paper-simulation experiments. [Research index](https://github.com/adityamourya-hub).
<!-- /portfolio-context -->


Automates a grid trading strategy for crypto

# Demo: paper run (no exchange, no keys, no real orders)

![Paper run](docs/demo/paper_run.png)

`demo/paper_run.py` executes `main.py` **unchanged** against an in-memory fake KuCoin client. It
uses the grid in `settings.json` (40 levels around 0.000031, 10 USDT per order, margin on), a
synthetic random-walk price (5 %/day volatility, one tick per 20 s loop) and a 0.1 % fee per fill.
Over 7 simulated days the bot placed 470 orders and got 431 fills. This seed trended up 13.5 %,
past the top of the grid, so the bot ended short and slightly negative after fees.

That is how grid bots behave in general: they earn on back-and-forth and lose when price trends out
of the range. Ten seeds, same settings (run on 2026-12-12):

| seed | 0 | 1 | 2 | 3 | 4 | 5 | 6 | 7 | 8 | 9 |
|---|---|---|---|---|---|---|---|---|---|---|
| price move | +3.8 % | +4.0 % | +4.2 % | −15.1 % | +13.5 % | −10.6 % | +5.6 % | +12.0 % | +15.3 % | −0.4 % |
| P&L after fees (USDT) | +6.16 | +8.49 | +6.47 | −12.92 | −2.95 | −2.79 | +6.52 | −2.96 | −8.20 | +8.14 |

Synthetic prices only: this shows what the code does and is not evidence of real-market returns.

![Run log](docs/demo/run_log.png)

```bash
pip install numpy matplotlib
python3 demo/paper_run.py --seed 4            # change --days / --vol / --seed to explore
```

# Setup

Set up `keys.json` with your KuCoin API keys. There is an example for how to do this in `keys.json.example`. Make sure that the API key that you use has trading permissions.

# Example Settings

Edit the settings in `settings.json`. Here are the parameters:

- `coin: string` - the symbol of cryptocurrency that you are trading (ex. BTC, ETH)
- `base: string` - the symbol of what you are using to trade with (ex. USDT, BTC)
- `orders: int` - the number of order that you would like to be placed at once (should be even, half above the center and half below)
- `order_size: float` - the amount of units in the base currency to buy or sell at each order
- `center_float: float` - the price of the coin in units of the base in the middle of the trading range
- `spacing: float` - how far to space out each order
- `margin: bool (0 or 1)` - trade on the margin account or not
