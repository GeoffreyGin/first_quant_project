"""Portfolio rules and a day-by-day simulation for the stock ranking strategy."""
from dataclasses import dataclass

import numpy as np
import pandas as pd


def choose(scores, tradable, held, hold, keep_until):
    """Stocks to own: held ones still ranked well, then the best of the rest."""
    ranked = scores.where(tradable).dropna().sort_values(ascending=False, kind="stable").index
    kept = [s for s in ranked[:keep_until] if s in held][:hold]
    fresh = [s for s in ranked if s not in kept][:hold - len(kept)]
    return kept + fresh


def target_values(value, chosen, cash, min_trade):
    """Money to hold in each stock: equal amounts of the chosen ones.

    value: money in each stock now. chosen: their positions in that array.
    Small changes are skipped, and buys shrink to fit the cash there is.
    """
    full = (cash + value.sum()) / max(len(chosen), 1)
    want = np.zeros(len(value))
    want[chosen] = full
    small = (want > 0) & (value > 0) & (np.abs(want - value) < min_trade * full)
    want[small] = value[small]
    buys = want - value
    need = np.clip(buys, 0, None).sum()
    room = cash + np.clip(-buys, 0, None).sum()
    if need > 0 and need > room:
        want = np.where(buys > 0, value + buys * room / need, want)
    return want


@dataclass
class Result:
    equity: pd.Series
    picks: dict
    traded_value: float
    costs: float


def run(panel, decisions, pick, cfg, start, end):
    """pick(date, held) returns the stocks to own equally from the next open.

    A stock whose prices stop is carried at its last price until the next
    decision, when it is sold.
    """
    close = panel["adj_close"].ffill().to_numpy()
    open_ = panel["adj_open"].to_numpy()
    days, symbols = panel["adj_close"].index, panel["adj_close"].columns
    col = {s: i for i, s in enumerate(symbols)}
    due = np.isin(days, decisions)
    slip = cfg["costs"]["slippage_bps"] / 1e4
    first = days.searchsorted(pd.Timestamp(start))
    last = days.searchsorted(pd.Timestamp(end), "right") - 1

    cash, value = float(cfg["portfolio"]["starting_equity"]), np.zeros(len(symbols))
    held, curve, picks = [], [], {}
    traded = costs = 0.0
    # Begin with the latest decision before the start, so day one is invested.
    earlier = np.flatnonzero(due[:first])
    order = pick(days[earlier[-1]], held) if len(earlier) else None

    for t in range(first, last + 1):
        at_open = np.where(np.isnan(open_[t]), close[t - 1], open_[t])
        own = value > 0
        value[own] *= at_open[own] / close[t - 1][own]
        if order is not None:
            want = target_values(value, [col[s] for s in order], cash, cfg["portfolio"]["min_trade"])
            change = np.abs(want - value).sum()
            cash += value.sum() - want.sum() - slip * change
            value, held, order = want, list(order), None
            traded += change
            costs += slip * change
        own = value > 0
        value[own] *= close[t][own] / at_open[own]
        curve.append(cash + value.sum())
        if due[t] and t < last:
            order = pick(days[t], held)
            picks[days[t]] = order
    return Result(pd.Series(curve, days[first:last + 1]), picks, traded, costs)
