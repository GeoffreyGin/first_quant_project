"""One live run: look at the account, decide, and queue orders for the next open.

Uses the same target_weights and target_shares as the backtest. Safe to run more
than once for the same day, because each order carries a fixed ID.
"""
from dataclasses import dataclass, field

import numpy as np
import pandas as pd

from .strategy import history_needed, target_shares, target_weights


class Refused(Exception):
    """Something looks wrong, so nothing was traded."""


@dataclass
class Plan:
    day: pd.Timestamp
    equity: float
    reason: str
    orders: list = field(default_factory=list)      # (symbol, qty, side, client_id)
    halt: bool = False


def last_session(sessions, now):
    """Latest finished trading day, and whether it was the last of its week."""
    done = [i for i, (_, close) in enumerate(sessions) if close + pd.Timedelta(minutes=20) <= now]
    if not done or done[-1] + 1 >= len(sessions):
        raise Refused("the trading calendar does not cover today")
    day, upcoming = sessions[done[-1]][0], sessions[done[-1] + 1][0]
    return day, day.to_period("W") != upcoming.to_period("W")


def make_plan(api, cfg, now, past_equity=(), halted=False, force=False):
    funds = list(cfg["funds"])
    if cfg["schedule"]["rebalance"] != "weekly":
        raise Refused("live trading supports weekly decisions only")
    fmt = "%Y-%m-%d"
    sessions = api.calendar((now - pd.Timedelta(days=12)).strftime(fmt),
                            (now + pd.Timedelta(days=12)).strftime(fmt))
    day, week_end = last_session(sessions, now)

    account, held = api.account(), api.positions()
    if account.get("trading_blocked") or account.get("account_blocked"):
        raise Refused("Alpaca has blocked trading on this account")
    strange = sorted(s for s, q in held.items() if s not in funds or q < 0)
    if strange:
        raise Refused(f"account holds positions this strategy did not open: {strange}")
    equity = float(account["equity"])
    plan = Plan(day, equity, "no decision due today")

    def order(symbol, change):
        side = "buy" if change > 0 else "sell"
        plan.orders.append((symbol, int(abs(change)), side, f"trend-{day:%Y%m%d}-{symbol}-{side}"))

    peak = max([equity, *past_equity])
    if halted or equity <= peak * (1 - cfg["risk"]["max_drawdown_halt"]):
        plan.halt, plan.reason = True, "safety halt: selling everything"
        for s, q in held.items():
            order(s, -q)
        return plan
    if not (week_end or force):
        return plan

    start = (day - pd.Timedelta(days=int(history_needed(cfg) * 1.6))).strftime(fmt)
    end = (now - pd.Timedelta(minutes=16)).strftime("%Y-%m-%dT%H:%M:%SZ")
    adjusted = api.daily_closes(funds, start, end, "all").loc[:day]
    raw = api.daily_closes(funds, start, end, "raw").loc[:day]
    if adjusted.empty or adjusted.index[-1] != day or raw.index[-1] != day:
        raise Refused(f"prices for {day.date()} are not available yet")
    window = adjusted.iloc[-history_needed(cfg):]
    if len(window) < history_needed(cfg) or window.isna().any().any() or raw.loc[day].isna().any():
        raise Refused("price history has gaps")

    weights = target_weights(window.to_numpy(), cfg)
    have = np.array([held.get(s, 0.0) for s in funds])
    want = target_shares(weights, equity, raw.loc[day].to_numpy(), have, cfg["sizing"]["min_trade"])
    plan.reason = "weekly decision" if week_end else "started by hand"
    for s, change in sorted(zip(funds, want - have), key=lambda x: x[1]):   # sells first
        if change:
            order(s, change)
    return plan


def execute(api, plan):
    """Queue the plan's orders. Returns how many were new."""
    if not plan.orders:
        return 0
    today = f"trend-{plan.day:%Y%m%d}-"
    others = [o for o in api.open_orders() if not o["client_order_id"].startswith(today)]
    if others:
        raise Refused(f"{len(others)} other orders are still open")
    new = 0
    for symbol, qty, side, client_id in plan.orders:
        if not api.order_exists(client_id):
            api.submit(symbol, qty, side, client_id)
            new += 1
    return new
