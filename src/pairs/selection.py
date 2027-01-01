"""Decide which pairs are tradable, using only the window passed in."""
import warnings
from dataclasses import dataclass

import numpy as np
from statsmodels.tsa.stattools import coint


@dataclass(frozen=True)
class Fit:
    a: str
    b: str
    alpha: float
    beta: float
    mean: float
    std: float
    pvalue: float
    half_life: float

    def z(self, price_a, price_b):
        spread = np.log(price_a) - self.alpha - self.beta * np.log(price_b)
        return (spread - self.mean) / self.std


def half_life(spread):
    """Days for half of a gap to close, from an AR(1) fit. inf if it never does."""
    slope = np.polyfit(spread[:-1], np.diff(spread), 1)[0]
    if slope >= 0:
        return np.inf
    if slope <= -1:
        return 0.0
    return -np.log(2) / np.log(1 + slope)


def fit_pair(a, b, close_a, close_b):
    x, y = np.log(close_b), np.log(close_a)
    beta, alpha = np.polyfit(x, y, 1)
    spread = y - alpha - beta * x
    with warnings.catch_warnings():
        warnings.simplefilter("ignore")
        pvalue = coint(y, x)[1]
    return Fit(a, b, alpha, beta, spread.mean(), spread.std(ddof=2), pvalue, half_life(spread))


def select(window, pairs, rules):
    """window: adjusted closes, one column per symbol, ending on the decision day."""
    fits = [fit_pair(p["a"], p["b"], window[p["a"]].to_numpy(), window[p["b"]].to_numpy())
            for p in pairs]
    ok = [f for f in fits
          if f.pvalue < rules["max_pvalue"]
          and rules["min_hedge_ratio"] <= f.beta <= rules["max_hedge_ratio"]
          and rules["min_half_life_days"] <= f.half_life <= rules["max_half_life_days"]]
    return sorted(ok, key=lambda f: f.pvalue)[:rules["max_active_pairs"]]
