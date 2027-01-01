"""Run the strategy on an Alpaca paper account.

Needs ALPACA_KEY_ID and ALPACA_SECRET_KEY in the environment. Places orders only
when TRADING_ENABLED is "true"; otherwise it prints what it would do.

Usage: python scripts/live.py [--rebalance-now]
"""
import os
import sys
from pathlib import Path

import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

from trend.alpaca import Alpaca  # noqa: E402
from trend.live import Refused, execute, make_plan  # noqa: E402
from trend.strategy import load_config  # noqa: E402

LOG, HALTED = ROOT / "live" / "equity.csv", ROOT / "live" / "HALTED"


def main():
    key, secret = os.environ.get("ALPACA_KEY_ID"), os.environ.get("ALPACA_SECRET_KEY")
    if not key or not secret:
        print("ALPACA_KEY_ID and ALPACA_SECRET_KEY are not set yet, so there is nothing to do.")
        return      # not an error, so the schedule stays quiet before setup
    enabled = os.environ.get("TRADING_ENABLED") == "true"
    log = (pd.read_csv(LOG, index_col="date") if LOG.exists()
           else pd.DataFrame(columns=["equity", "orders", "reason"], index=pd.Index([], name="date")))
    api = Alpaca(key, secret)
    try:
        plan = make_plan(api, load_config(), pd.Timestamp.now(tz="UTC"), list(log["equity"]),
                         HALTED.exists(), "--rebalance-now" in sys.argv)
        print(f"{plan.day.date()}  equity ${plan.equity:,.2f}  {plan.reason}")
        for symbol, qty, side, _ in plan.orders:
            print(f"  {side} {qty} {symbol}")
        if not enabled:
            print("Dry run: TRADING_ENABLED is not true, so nothing was sent or logged.")
            return
        if plan.halt:
            HALTED.write_text(f"Halted after {plan.day.date()}. Delete this file to resume.\n")
        print(f"{execute(api, plan)} new orders sent to the paper account.")
    except Refused as e:
        sys.exit(f"Nothing traded: {e}")
    day = str(plan.day.date())
    if day not in log.index:      # a repeat run keeps the first record
        log.loc[day] = [round(plan.equity, 2), len(plan.orders), plan.reason]
        log.to_csv(LOG)


if __name__ == "__main__":
    main()
