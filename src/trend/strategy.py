"""The trading decision. Backtest and live trading both call target_weights."""
import tomllib
from pathlib import Path

import numpy as np

DEFAULT_PATH = Path(__file__).resolve().parents[2] / "config" / "trend.toml"


def load_config(path=DEFAULT_PATH):
    with open(path, "rb") as f:
        return tomllib.load(f)


def history_needed(cfg):
    return max(cfg["signal"]["lookbacks"] + [cfg["sizing"]["vol_days"]]) + 1


def trend_scores(closes, lookbacks):
    """Share of lookbacks with a positive return, per fund."""
    return np.mean([closes[-1] > closes[-1 - n] for n in lookbacks], axis=0)


def base_weights(closes, vol_days, max_weight):
    """Inverse-volatility weights, capped. Money above a cap stays in cash."""
    vol = np.diff(np.log(closes[-vol_days - 1:]), axis=0).std(axis=0, ddof=1)
    inverse = 1 / vol
    return np.minimum(inverse / inverse.sum(), max_weight)


def target_weights(closes, cfg):
    """closes: dividend-adjusted closes, oldest first, one column per fund,
    ending on the decision day. Returns the share of equity for each fund."""
    weights = base_weights(closes, cfg["sizing"]["vol_days"], cfg["sizing"]["max_weight"])
    if not cfg["signal"]["lookbacks"]:      # always invested, for comparison
        return weights
    return weights * trend_scores(closes, cfg["signal"]["lookbacks"])


def target_shares(weights, equity, prices, held, min_trade):
    """Whole shares to own. Keeps the current holding when the change is tiny."""
    want = np.floor(weights * equity / prices)
    small = np.abs(want - held) * prices < min_trade * equity
    return np.where(small & (weights > 0), held, want)
