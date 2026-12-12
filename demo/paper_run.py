#!/usr/bin/env python3
"""Paper-trade main.py against a fake exchange. No network, no API keys, no real orders.

main.py is executed unchanged. Before it runs, `kucoin.client.Client` is replaced by a small
in-memory exchange and `time.sleep(20)` advances a simulated clock along a synthetic price path:
  * price: geometric random walk around settings.json's centre price, one tick per 20 s loop
  * a resting limit buy fills when the price trades at or below it, a sell at or above it
  * every fill pays a 0.1 % taker-style fee (KuCoin's default spot tier)
This shows what the bot's grid logic does; it is not a backtest on real market data and says
nothing about future returns.

Usage:  python3 demo/paper_run.py --days 7 --vol 0.05 --seed 4 --out docs/demo
"""
import argparse
import json
import math
import os
import random
import sys
import tempfile
import types

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402
import numpy as np  # noqa: E402

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
FEE = 0.001


class StopRun(Exception):
    pass


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--days", type=float, default=7)
    ap.add_argument("--vol", type=float, default=0.05, help="daily volatility of the synthetic walk")
    ap.add_argument("--seed", type=int, default=4)
    ap.add_argument("--out", default=os.path.join(ROOT, "docs/demo"))
    a = ap.parse_args()
    os.makedirs(a.out, exist_ok=True)
    settings = json.load(open(os.path.join(ROOT, "settings.json")))
    rng = random.Random(a.seed)
    n_steps = int(a.days * 86400 / 20)
    sigma = a.vol * math.sqrt(20 / 86400)
    state = {"price": settings["center"], "t": 0, "orders": {}, "next_id": 0,
             "coin": 0.0, "quote": 0.0, "fees": 0.0, "fills": [], "path": [], "placed": 0}

    def fill_orders():
        p = state["price"]
        for oid, o in list(state["orders"].items()):
            if (o["side"] == "buy" and p <= o["price"]) or (o["side"] == "sell" and p >= o["price"]):
                notional = o["price"] * o["size"]
                if o["side"] == "buy":
                    state["coin"] += o["size"]; state["quote"] -= notional
                else:
                    state["coin"] -= o["size"]; state["quote"] += notional
                state["fees"] += notional * FEE; state["quote"] -= notional * FEE
                state["fills"].append((state["t"], o["side"], o["price"]))
                del state["orders"][oid]

    class FakeClient:
        SIDE_BUY, SIDE_SELL = "buy", "sell"

        def __init__(self, *args, **kw):
            pass

        def get_ticker(self, pair):
            return {"price": str(state["price"])}

        def get_orders(self, pair, limit=50, status="active"):
            return {"items": [{"price": str(o["price"]), "side": o["side"]} for o in state["orders"].values()]}

        def _add(self, side, price, size):
            state["orders"][state["next_id"]] = {"side": side, "price": float(price), "size": float(size)}
            state["next_id"] += 1; state["placed"] += 1

        def create_limit_order(self, pair, side, price, size):
            self._add(side, price, size)

        def _post(self, path, signed, data):
            self._add(data["side"], data["price"], data["size"])

        def cancel_all_orders(self, symbol=None):
            state["orders"].clear()

    fake_kucoin = types.ModuleType("kucoin"); fake_client = types.ModuleType("kucoin.client"); fake_utils = types.ModuleType("kucoin.utils")
    fake_client.Client = FakeClient
    fake_utils.flat_uuid = lambda: f"{state['next_id']:08d}"
    sys.modules.update({"kucoin": fake_kucoin, "kucoin.client": fake_client, "kucoin.utils": fake_utils})

    import time as real_time

    def fake_sleep(_s):
        state["t"] += 1
        state["price"] *= math.exp(sigma * rng.gauss(0, 1) - 0.5 * sigma * sigma)
        state["path"].append((state["t"], state["price"]))
        fill_orders()
        if state["t"] >= n_steps:
            raise StopRun

    real_time.sleep = fake_sleep
    log = []
    real_print = print
    src = open(os.path.join(ROOT, "main.py")).read()
    with tempfile.TemporaryDirectory() as d:
        json.dump({"API_KEY": "paper", "API_SECRET": "paper", "API_PASSPHRASE": "paper"}, open(os.path.join(d, "keys.json"), "w"))
        json.dump(settings, open(os.path.join(d, "settings.json"), "w"))
        cwd = os.getcwd(); os.chdir(d)
        g = {"__name__": "__main__", "print": lambda *x, **k: log.append(" ".join(map(str, x)))}
        try:
            exec(compile(src, "main.py", "exec"), g)
        except StopRun:
            pass
        finally:
            os.chdir(cwd)

    p_end = state["price"]
    mtm = state["quote"] + state["coin"] * p_end
    buys = sum(1 for f in state["fills"] if f[1] == "buy"); sells = len(state["fills"]) - buys
    path = np.array(state["path"])
    real_print(f"settings.json: {settings['coin']}-{settings['base']}, {settings['orders']} levels spaced {settings['spacing']:.8f} "
               f"around {settings['center']:.8f}, {settings['order_size']} {settings['base']} per order")
    real_print(f"synthetic price walk: {a.days:.0f} days, {a.vol * 100:.0f} %/day vol, seed {a.seed}: "
               f"start {settings['center']:.8f}, end {p_end:.8f} ({100 * (p_end / settings['center'] - 1):+.1f} %), "
               f"range {path[:, 1].min():.8f}-{path[:, 1].max():.8f}")
    real_print(f"main.py loop ran {n_steps} times (one per simulated 20 s); first lines it printed:")
    for line in log[:4]:
        real_print(f"    {line}")
    real_print(f"orders placed {state['placed']}, fills {len(state['fills'])} ({buys} buys / {sells} sells), fees {state['fees']:.2f} {settings['base']}")
    real_print(f"end inventory {state['coin']:,.0f} {settings['coin']}; mark-to-market P&L {mtm:+.2f} {settings['base']} (after fees)")

    days = path[:, 0] * 20 / 86400
    fig, ax = plt.subplots(2, 1, figsize=(13, 7), sharex=True, gridspec_kw={"height_ratios": [2.2, 1]})
    levels = sorted({round(settings["center"] + settings["spacing"] * (i + 0.5) * s, settings["decimals"])
                     for i in range(settings["orders"] // 2) for s in (-1, 1)})
    for lv in levels:
        ax[0].axhline(lv, color="#e2e8f0", lw=0.6, zorder=0)
    ax[0].plot(days, path[:, 1], color="#2d3748", lw=0.8, label="synthetic price")
    fb = np.array([(f[0] * 20 / 86400, f[2]) for f in state["fills"] if f[1] == "buy"])
    fs = np.array([(f[0] * 20 / 86400, f[2]) for f in state["fills"] if f[1] == "sell"])
    if len(fb):
        ax[0].scatter(fb[:, 0], fb[:, 1], marker="^", color="#2f855a", s=22, label=f"buy fills ({len(fb)})", zorder=3)
    if len(fs):
        ax[0].scatter(fs[:, 0], fs[:, 1], marker="v", color="#c53030", s=22, label=f"sell fills ({len(fs)})", zorder=3)
    ax[0].set_ylabel(f"{settings['coin']} price ({settings['base']})"); ax[0].legend(loc="upper left", fontsize=8)
    ax[0].set_title("main.py on a paper exchange: grid levels (grey), fills, synthetic price — not real market data", loc="left")
    # running position
    pos, t_f = [0.0], [0.0]
    q = 0.0
    for f in state["fills"]:
        size = settings["order_size"] / f[2]
        q += size if f[1] == "buy" else -size
        t_f.append(f[0] * 20 / 86400); pos.append(q)
    t_f.append(days[-1]); pos.append(q)
    ax[1].step(t_f, pos, where="post", color="#2b6cb0")
    ax[1].axhline(0, color="#a0aec0", lw=0.8)
    ax[1].set_ylabel(f"inventory ({settings['coin']})"); ax[1].set_xlabel("simulated days")
    for axx in ax:
        axx.grid(alpha=0.25)
    fig.tight_layout(); fig.savefig(os.path.join(a.out, "paper_run.png"), dpi=110)
    real_print(f"wrote {a.out}/paper_run.png")


if __name__ == "__main__":
    main()
