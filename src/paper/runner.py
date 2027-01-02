"""One live run: look at the account, decide, and queue orders for the next open.

The strategy object makes the decision with the same code as its backtest. Safe to
run more than once for the same day, because each order carries a fixed ID.
"""
from dataclasses import dataclass, field

import pandas as pd


class Refused(Exception):
    """Something looks wrong, so nothing was traded."""


@dataclass
class Plan:
    day: pd.Timestamp
    equity: float
    reason: str
    prefix: str
    orders: list = field(default_factory=list)      # (symbol, qty, side, client_id)
    halt: bool = False
    held: dict = field(default_factory=dict)        # symbol -> shares before these orders


def last_session(sessions, now):
    """Latest finished trading day, and whether it was the last of its week."""
    done = [i for i, (_, close) in enumerate(sessions) if close + pd.Timedelta(minutes=20) <= now]
    if not done or done[-1] + 1 >= len(sessions):
        raise Refused("the trading calendar does not cover today")
    day, upcoming = sessions[done[-1]][0], sessions[done[-1] + 1][0]
    return day, day.to_period("W") != upcoming.to_period("W")


def make_plan(api, strategy, now, past_equity=(), halted=False, force=False):
    fmt = "%Y-%m-%d"
    sessions = api.calendar((now - pd.Timedelta(days=12)).strftime(fmt),
                            (now + pd.Timedelta(days=12)).strftime(fmt))
    day, week_end = last_session(sessions, now)

    account, held = api.account(), api.positions()
    if account.get("trading_blocked") or account.get("account_blocked"):
        raise Refused("Alpaca has blocked trading on this account")
    strange = sorted(s for s, q in held.items() if q < 0 or not strategy.trades(s))
    if strange:
        raise Refused(f"the account holds positions {strategy.name} would not open: {strange}")
    equity = float(account["equity"])
    plan = Plan(day, equity, "no decision due today", f"{strategy.name}-{day:%Y%m%d}-", held=held)

    def order(symbol, change):
        side = "buy" if change > 0 else "sell"
        plan.orders.append((symbol, int(abs(change)), side, f"{plan.prefix}{symbol}-{side}"))

    peak = max([equity, *past_equity])
    if halted or equity <= peak * (1 - strategy.max_drawdown):
        plan.halt, plan.reason = True, "safety halt: selling everything"
        for s, q in held.items():
            order(s, -q)
        return plan
    if not (week_end or force):
        return plan

    changes = strategy.changes(api, day, now, equity, held)
    plan.reason = "weekly decision" if week_end else "started by hand"
    for s, change in sorted(changes.items(), key=lambda x: x[1]):       # sells first
        if change:
            order(s, change)
    return plan


def execute(api, plan):
    """Queue the plan's orders. Returns how many were new."""
    if not plan.orders:
        return 0
    others = [o for o in api.open_orders() if not o["client_order_id"].startswith(plan.prefix)]
    if others:
        raise Refused(f"{len(others)} other orders are still open")
    new = 0
    for symbol, qty, side, client_id in plan.orders:
        if not api.order_exists(client_id):
            api.submit(symbol, qty, side, client_id)
            new += 1
    return new


def bars_until(api, symbols, day, now, calendar_days):
    """Adjusted and plain daily bars up to the decision day."""
    start = (day - pd.Timedelta(days=calendar_days)).strftime("%Y-%m-%d")
    end = (now - pd.Timedelta(minutes=16)).strftime("%Y-%m-%dT%H:%M:%SZ")
    adjusted, raw = ({k: v.loc[:day] for k, v in api.daily_bars(symbols, start, end, a).items()}
                     for a in ("all", "raw"))
    if any(x["close"].empty or x["close"].index[-1] != day for x in (adjusted, raw)):
        raise Refused(f"prices for {day.date()} are not available yet")
    return adjusted, raw
