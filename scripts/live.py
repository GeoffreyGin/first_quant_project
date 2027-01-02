"""Run a strategy on an Alpaca paper account.

Needs ALPACA_KEY_ID and ALPACA_SECRET_KEY in the environment. STRATEGY is "ranking"
(the default) or "trend". Places orders only when TRADING_ENABLED is "true";
otherwise it prints what it would do.

Usage: python scripts/live.py [--rebalance-now]
"""
import os
import sys
from pathlib import Path

import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

from paper.alpaca import Alpaca  # noqa: E402
from paper.ranking import RankingStrategy  # noqa: E402
from paper.runner import Refused, execute, make_plan  # noqa: E402
from paper.trend import TrendStrategy  # noqa: E402

STRATEGIES = {"ranking": RankingStrategy, "trend": TrendStrategy}


def read(path, columns, index):
    if path.exists():
        return pd.read_csv(path, index_col=index)
    return pd.DataFrame(columns=columns, index=pd.Index([], name=index))


def main():
    key, secret = os.environ.get("ALPACA_KEY_ID"), os.environ.get("ALPACA_SECRET_KEY")
    missing = [n for n, v in (("ALPACA_KEY_ID", key), ("ALPACA_SECRET_KEY", secret)) if not v]
    if missing:
        message = f"Not set: {', '.join(missing)}. Add them as repository secrets for Actions."
        if "--rebalance-now" in sys.argv:       # started by a person, so show it as a failure
            sys.exit(message)
        print(message)          # not an error on the schedule, so it stays quiet before setup
        return
    name = os.environ.get("STRATEGY") or "ranking"
    if name not in STRATEGIES:
        sys.exit(f"STRATEGY must be one of {sorted(STRATEGIES)}, not {name!r}")
    enabled = os.environ.get("TRADING_ENABLED") == "true"
    folder = ROOT / "live" / name
    halted = folder / "HALTED"
    log = read(folder / "equity.csv", ["equity", "orders", "reason"], "date")
    api = Alpaca(key, secret)
    try:
        plan = make_plan(api, STRATEGIES[name](), pd.Timestamp.now(tz="UTC"), list(log["equity"]),
                         halted.exists(), "--rebalance-now" in sys.argv)
        print(f"{name}  {plan.day.date()}  equity ${plan.equity:,.2f}  {plan.reason}")
        waiting = api.open_orders()
        print(f"Account now: {len(plan.held)} stocks held, {len(waiting)} orders waiting to fill")
        for symbol, qty in sorted(plan.held.items()):
            print(f"  holds {qty:g} {symbol}")
        print(f"Orders for this decision: {len(plan.orders)}")
        for symbol, qty, side, _ in plan.orders:
            print(f"  {side} {qty} {symbol}")
        if not enabled:
            print("Practice run: TRADING_ENABLED is not true, so nothing was sent or logged.")
            return
        folder.mkdir(parents=True, exist_ok=True)
        if plan.halt:
            halted.write_text(f"Halted after {plan.day.date()}. Delete this file to resume.\n")
        print(f"{execute(api, plan)} new orders sent to the paper account.")
    except Refused as e:
        sys.exit(f"Nothing traded: {e}")
    day = str(plan.day.date())
    if day not in log.index:      # a repeat run keeps the first record
        log.loc[day] = [round(plan.equity, 2), len(plan.orders), plan.reason]
        log.to_csv(folder / "equity.csv")
        if plan.orders:
            rows = pd.DataFrame([(day, s, side, q) for s, q, side, _ in plan.orders],
                                columns=["date", "symbol", "side", "shares"])
            path = folder / "orders.csv"
            rows.to_csv(path, mode="a", header=not path.exists(), index=False)


if __name__ == "__main__":
    main()
