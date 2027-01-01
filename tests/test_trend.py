import copy

import numpy as np
import pandas as pd
import pytest

from trend.backtest import decision_days, run
from trend.strategy import base_weights, load_config, target_shares, target_weights, trend_scores

N, NAMES = 600, list(load_config()["funds"])
IDX = pd.bdate_range("2015-01-01", periods=N)


def prices(seed=0, dividend_drag=0.0):
    rng = np.random.default_rng(seed)
    close = 100 * np.exp(np.cumsum(rng.normal(0.0003, 0.01, (N, 8)), axis=0))
    open_ = close * np.exp(rng.normal(0, 0.003, (N, 8)))
    factor = np.exp(dividend_drag * (np.arange(N) - N + 1))[:, None]
    t = {"close": close, "open": open_, "adj_close": close * factor, "adj_open": open_ * factor}
    return {k: pd.DataFrame(v, IDX, NAMES) for k, v in t.items()}


def config(**sections):
    cfg = copy.deepcopy(load_config())
    for k, v in sections.items():
        cfg[k].update(v)
    return cfg


def go(p, cfg, **kw):
    return run(p, cfg, IDX[300], IDX[-1], **kw)


def test_scores_count_positive_lookbacks():
    c = np.array([[10.0, 10], [12, 9], [11, 8]])
    assert trend_scores(c, [1, 2]) == pytest.approx([0.5, 0])


def test_calmer_funds_get_more_and_caps_hold():
    rng = np.random.default_rng(0)
    c = np.exp(np.cumsum(rng.normal(0, [0.001, 0.01, 0.02], (200, 3)), axis=0))
    w = base_weights(c, 60, 0.25)
    assert w[0] == 0.25 and w[1] > w[2] and w.sum() < 1


def test_never_short_or_borrowed():
    res = go(prices(), config())
    assert (res.weights >= 0).all().all()
    assert res.weights.sum(axis=1).max() <= 1.02


def test_falling_funds_are_sold_completely():
    c = np.tile(np.linspace(2, 1, 300)[:, None], (1, 8)) * (1 + 0.001 * np.random.default_rng(0).random((300, 8)))
    assert (target_weights(c, load_config()) == 0).all()
    assert target_shares(np.array([0.0]), 1e5, np.array([100.0]), np.array([3.0]), 0.01)[0] == 0


def test_small_changes_are_skipped():
    got = target_shares(np.array([0.1, 0.2]), 1e5, np.array([100.0, 100]), np.array([95.0, 100]), 0.01)
    assert list(got) == [95, 200]


def test_changing_the_future_does_not_change_the_past():
    a = prices()
    b = {k: v.copy() for k, v in a.items()}
    shock = np.random.default_rng(5).uniform(0.5, 1.5, (N - 450, 8))
    for v in b.values():
        v.iloc[450:] *= shock
    ra, rb = go(a, config()), go(b, config())
    pd.testing.assert_series_equal(ra.equity[:IDX[449]], rb.equity[:IDX[449]])
    assert not ra.equity.equals(rb.equity)


def test_buy_and_hold_matches_hand_calculation_with_dividends():
    p = prices(dividend_drag=0.0001)
    only_first = lambda t, closes: np.array([0.999] + [0] * 7)
    cfg = config(sizing={"min_trade": 1.0}, costs={"slippage_bps": 5.0}, risk={"max_drawdown_halt": 0.99})
    res = go(p, cfg, decide=only_first)
    s = NAMES[0]
    close, aclose, open_, aopen = (p[k][s].to_numpy() for k in ("close", "adj_close", "open", "adj_open"))
    # min_trade = 100% of equity means even the first buy is skipped
    assert res.trades == 0 and res.equity.iloc[-1] == 100_000

    cfg["sizing"]["min_trade"] = 0.5
    res = go(p, cfg, decide=only_first)
    q = np.floor(0.999 * 100_000 / close[299])
    gain = q * open_[300] * (aclose[300] / aopen[300] - 1)
    gain += sum(q * close[t - 1] * (aopen[t] / aclose[t - 1] - 1) + q * open_[t] * (aclose[t] / aopen[t] - 1)
                for t in range(301, N))
    assert res.trades == 1
    assert res.equity.iloc[-1] == pytest.approx(100_000 + gain - 5e-4 * q * open_[300])
    assert gain > q * (close[-1] - open_[300])      # dividends were counted


def test_halt_sells_everything():
    p = prices()
    for v in p.values():
        v.iloc[400:] *= 0.4
    res = go(p, config(signal={"lookbacks": []}))
    assert res.halted_on == IDX[400]
    assert (res.weights.loc[IDX[401]:] == 0).all().all()


def test_weekly_decision_days():
    d = pd.to_datetime(["2024-03-27", "2024-03-28", "2024-04-01", "2024-04-02"])  # Good Friday closed
    assert list(decision_days(d, "weekly")) == [False, True, False, False]
