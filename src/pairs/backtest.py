"""Day-by-day simulation of the rules in docs/strategy_rules.md.

Order of events each day: fill yesterday's decisions at the open, mark to the
close, then decide what to do tomorrow. Nothing after today's close is read.

Cash earns no interest, so returns can be read as returns above cash.
"""
from dataclasses import dataclass, field

import numpy as np
import pandas as pd

from .selection import Fit, select


@dataclass
class Position:
    fit: Fit
    side: int              # +1 long A / short B, -1 the reverse
    units: dict            # symbol -> signed units on the adjusted price scale
    entry_date: pd.Timestamp
    days: int = 0
    pnl: float = 0.0       # after costs
    costs: float = 0.0


@dataclass
class Result:
    equity: pd.Series
    trades: pd.DataFrame
    selections: list = field(default_factory=list)
    gross: pd.Series = None
    halted_on: object = None


def size(fit, side, budget, raw_a, raw_b):
    """Whole shares of each leg, split 1 : hedge ratio by value."""
    qa = np.floor(budget / (1 + fit.beta) / raw_a)
    qb = np.floor(budget * fit.beta / (1 + fit.beta) / raw_b)
    return side * qa, -side * qb


def run(prices, cfg, start, end):
    close, open_, raw_open = prices["adj_close"], prices["adj_open"], prices["open"]
    sel, trd, siz, cost, risk = (cfg[k] for k in
                                 ("selection", "trading", "sizing", "costs", "risk"))
    slip, borrow = cost["slippage_bps"] / 1e4, cost["borrow_fee_annual"] / 252
    days = close.index
    first, last = days.searchsorted(pd.Timestamp(start)), days.searchsorted(pd.Timestamp(end), "right") - 1
    if first + 1 < sel["lookback_days"]:
        raise ValueError("not enough history before the start date")

    cash_equity = peak = float(siz["starting_equity"])
    positions, active, blocked = {}, {}, {}
    to_open, to_close = {}, {}
    equity, gross, trades, selections, halted_on = [], [], [], [], None

    def charge(pos, amount):
        nonlocal cash_equity
        cash_equity -= amount
        pos.pnl -= amount
        pos.costs += amount

    def mark(pos, before, after):
        nonlocal cash_equity
        gain = sum(u * (after[s] - before[s]) for s, u in pos.units.items())
        cash_equity += gain
        pos.pnl += gain

    def finish(key, price, day, reason):
        pos = positions.pop(key)
        charge(pos, slip * sum(abs(u) * price[s] for s, u in pos.units.items()))
        trades.append({"pair": "/".join(key), "side": pos.side, "entry": pos.entry_date,
                       "exit": day, "days": pos.days, "pnl": pos.pnl,
                       "costs": pos.costs, "reason": reason})

    for t in range(first, last + 1):
        day, o, c = days[t], open_.iloc[t], close.iloc[t]
        prev = close.iloc[t - 1]
        start_equity = cash_equity

        # 1. Open: overnight move, then yesterday's decisions.
        for pos in positions.values():
            mark(pos, prev, o)
        for key, reason in to_close.items():
            finish(key, o, day, reason)
        for key, (fit, side) in to_open.items():
            raw = raw_open.iloc[t]
            qa, qb = size(fit, side, siz["gross_per_pair"] * start_equity, raw[fit.a], raw[fit.b])
            if qa == 0 or qb == 0:
                continue
            # Convert shares to the adjusted scale so dividends are included.
            units = {fit.a: qa * raw[fit.a] / o[fit.a], fit.b: qb * raw[fit.b] / o[fit.b]}
            pos = positions[key] = Position(fit, side, units, day)
            charge(pos, slip * sum(abs(u) * o[s] for s, u in units.items()))
        to_open, to_close = {}, {}

        # 2. Close: intraday move and borrow fee.
        for pos in positions.values():
            mark(pos, o, c)
            charge(pos, borrow * sum(-u * c[s] for s, u in pos.units.items() if u < 0))
            pos.days += 1
        equity.append(cash_equity)
        gross.append(sum(abs(u) * c[s] for p in positions.values() for s, u in p.units.items()))
        peak = max(peak, cash_equity)

        # 3. Decide for tomorrow.
        if halted_on is not None or t == last:
            continue
        if cash_equity <= peak * (1 - risk["max_drawdown_halt"]):
            halted_on = day
            to_close = {k: "halt" for k in positions}
            continue
        if (t - first) % sel["refit_every_days"] == 0:
            window = close.iloc[t + 1 - sel["lookback_days"]: t + 1]
            active = {(f.a, f.b): f for f in select(window, cfg["pairs"], sel)}
            selections.append((day, list(active.values())))
        for key, pos in positions.items():
            z = pos.fit.z(c[pos.fit.a], c[pos.fit.b])
            if -pos.side * z <= trd["exit_z"]:
                to_close[key] = "converged"
            elif abs(z) >= trd["stop_z"]:
                to_close[key] = "stop"
                blocked[key] = np.sign(z)
            elif key not in active:
                to_close[key] = "deselected"
            elif pos.days >= trd["max_holding_days"]:
                to_close[key] = "time"
        daily_ok = cash_equity > start_equity * (1 - risk["daily_loss_limit"])
        for key, fit in active.items():
            z = fit.z(c[fit.a], c[fit.b])
            if key in blocked and np.sign(z) != blocked[key]:
                del blocked[key]
            if key in positions or key in blocked or not daily_ok:
                continue
            if trd["entry_z"] < abs(z) < trd["stop_z"]:
                to_open[key] = (fit, -int(np.sign(z)))

    # Close whatever is left at the final close so its costs are counted.
    for key in list(positions):
        finish(key, close.iloc[last], days[last], "end of test")
    equity[-1] = cash_equity
    index = days[first:last + 1]
    return Result(pd.Series(equity, index), pd.DataFrame(trades), selections,
                  pd.Series(gross, index), halted_on)
