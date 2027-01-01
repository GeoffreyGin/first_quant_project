"""Day-by-day simulation of docs/trend_rules.md.

Each day: trade yesterday's decision at the open, mark to the close, then decide.
Nothing after today's close is read, apart from the exchange calendar.
"""
from dataclasses import dataclass

import numpy as np
import pandas as pd

from .strategy import history_needed, target_shares, target_weights


@dataclass
class Result:
    equity: pd.Series
    weights: pd.DataFrame      # share of equity held at each close
    trades: int
    traded_value: float
    costs: float
    halted_on: object


def decision_days(days, rebalance):
    """True on the last trading day of each week or month."""
    period = days.to_period({"weekly": "W", "monthly": "M"}[rebalance])
    return np.r_[period[:-1] != period[1:], False]


def run(prices, cfg, start, end, decide=None):
    """decide(t, closes) can replace the strategy, for comparison runs."""
    adj_close = prices["adj_close"].to_numpy()
    adj_open = prices["adj_open"].to_numpy()
    open_ = prices["open"].to_numpy()
    close = prices["close"].to_numpy()
    days = prices["adj_close"].index
    need = history_needed(cfg)
    first = days.searchsorted(pd.Timestamp(start))
    last = days.searchsorted(pd.Timestamp(end), "right") - 1
    if first + 1 < need:
        raise ValueError("not enough history before the start date")
    decide = decide or (lambda t, closes: target_weights(closes, cfg))
    due = decision_days(days, cfg["schedule"]["rebalance"])
    slip = cfg["costs"]["slippage_bps"] / 1e4

    equity = peak = float(cfg["sizing"]["starting_equity"])
    held = np.zeros(adj_close.shape[1])
    order, halted_on = None, None
    curve, weights, trades, traded, costs = [], [], 0, 0.0, 0.0

    # Decide on the day before the start so the first day is not idle.
    if first + 1 > need:
        order = target_shares(decide(first - 1, adj_close[:first]), equity, close[first - 1],
                              held, cfg["sizing"]["min_trade"])

    for t in range(first, last + 1):
        # Dividends show up as the gap between adjusted and plain returns, and
        # are treated as cash received.
        equity += (held * close[t - 1] * (adj_open[t] / adj_close[t - 1] - 1)).sum()
        if order is not None:
            value = np.abs(order - held) * open_[t]
            trades += int((value > 0).sum())
            traded += value.sum()
            costs += slip * value.sum()
            equity -= slip * value.sum()
            held, order = order, None
        equity += (held * open_[t] * (adj_close[t] / adj_open[t] - 1)).sum()
        curve.append(equity)
        weights.append(held * close[t] / equity)

        peak = max(peak, equity)
        if halted_on is not None or t == last:
            continue
        if equity <= peak * (1 - cfg["risk"]["max_drawdown_halt"]):
            halted_on, order = days[t], np.zeros_like(held)
        elif due[t]:
            order = target_shares(decide(t, adj_close[:t + 1]), equity, close[t],
                                  held, cfg["sizing"]["min_trade"])

    index = days[first:last + 1]
    return Result(pd.Series(curve, index), pd.DataFrame(weights, index, prices["adj_close"].columns),
                  trades, traded, costs, halted_on)
