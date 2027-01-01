import copy

import numpy as np
import pandas as pd
import pytest

from pairs import backtest
from pairs.config import load_config
from pairs.selection import Fit, fit_pair, half_life, select

N = 700
IDX = pd.bdate_range("2015-01-01", periods=N)


def config(**costs):
    cfg = copy.deepcopy(load_config())
    cfg["pairs"] = [{"a": "A", "b": "B", "why": ""}]
    cfg["costs"].update(costs)
    return cfg


def tables(close, open_=None):
    open_ = close if open_ is None else open_
    return {"adj_close": close, "adj_open": open_, "open": open_}


def linked(seed=0):
    """Two prices whose log gap reverts to zero with a half-life near 7 days."""
    rng = np.random.default_rng(seed)
    b = np.cumsum(rng.normal(0, 0.01, N))
    gap = np.zeros(N)
    for i in range(1, N):
        gap[i] = 0.9 * gap[i - 1] + rng.normal(0, 0.01)
    return pd.DataFrame({"A": 50 * np.exp(b + gap), "B": 40 * np.exp(b)}, IDX)


def go(prices, cfg):
    return backtest.run(prices, cfg, IDX[300], IDX[-1])


def test_fit_recovers_a_known_link():
    df = linked()
    f = fit_pair("A", "B", df["A"].to_numpy(), df["B"].to_numpy())
    assert f.beta == pytest.approx(1, abs=0.1)
    assert f.pvalue < 0.01
    assert 4 < f.half_life < 11


def test_half_life_of_trend_is_infinite():
    assert half_life(1.01 ** np.arange(100)) == np.inf


def test_unrelated_prices_are_rarely_selected():
    rng = np.random.default_rng(1)
    hits = 0
    for _ in range(100):
        w = pd.DataFrame(np.exp(np.cumsum(rng.normal(0, 0.01, (252, 2)), 0)), columns=["A", "B"])
        hits += len(select(w, [{"a": "A", "b": "B"}], load_config()["selection"]))
    assert hits <= 12


def test_profits_on_truly_linked_pairs():
    # Any one random history can be unlucky, so judge eight of them together.
    runs = [go(tables(linked(seed)), config()) for seed in range(8)]
    trades = pd.concat([r.trades for r in runs])
    assert len(trades) > 30
    assert (trades["reason"] == "converged").mean() > 0.6
    assert np.mean([r.equity.iloc[-1] for r in runs]) > 100_000


def test_changing_the_future_does_not_change_the_past():
    a = linked()
    b = a.copy()
    b.iloc[500:] *= np.random.default_rng(5).uniform(0.5, 1.5, (N - 500, 2))
    ra, rb = go(tables(a), config()), go(tables(b), config())
    pd.testing.assert_series_equal(ra.equity[:IDX[499]], rb.equity[:IDX[499]])
    assert not ra.equity.equals(rb.equity)


def test_trade_pnl_adds_up_to_equity_change():
    res = go(tables(linked()), config())
    assert res.equity.iloc[-1] - 100_000 == pytest.approx(res.trades["pnl"].sum())


def scripted(monkeypatch, gaps, **costs):
    """Fixed pair (mean 0, sd 1%, hedge ratio 1), with B flat at 100."""
    fit = Fit("A", "B", 0.0, 1.0, 0.0, 0.01, 0.0, 5.0)
    monkeypatch.setattr(backtest, "select", lambda *a: [fit])
    gap = np.zeros(N)
    gap[310:310 + len(gaps)] = gaps
    close = pd.DataFrame({"A": 100 * np.exp(gap), "B": 100.0}, IDX)
    return go(tables(close), config(**costs)), close


def test_fill_is_next_open_and_costs_match_by_hand(monkeypatch):
    res, close = scripted(monkeypatch, [0.025, 0.024, 0.010, -0.001])
    t = res.trades.iloc[0]
    assert (t["entry"], t["exit"]) == (IDX[311], IDX[314])
    assert t["side"] == -1 and t["reason"] == "converged"

    a_in, a_out = close["A"].iloc[311], close["A"].iloc[314]
    qa, qb = np.floor(10_000 / a_in), 100
    shorts = [close["A"].iloc[i] * qa for i in (311, 312, 313)]
    costs = 5e-4 * (qa * a_in + qb * 100 + qa * a_out + qb * 100) + 0.005 / 252 * sum(shorts)
    assert t["costs"] == pytest.approx(costs)
    assert t["pnl"] == pytest.approx(qa * (a_in - a_out) - costs)


def test_stop_blocks_reentry_until_gap_crosses_zero(monkeypatch):
    res, _ = scripted(monkeypatch, [0.025, 0.03, 0.045, 0.03, 0.025, -0.001, 0.025, 0.01, -0.001])
    assert list(res.trades["reason"]) == ["stop", "converged"]
    assert res.trades["entry"].iloc[1] == IDX[317]


def test_time_limit(monkeypatch):
    res, _ = scripted(monkeypatch, [0.025] * 42)
    assert res.trades.iloc[0]["reason"] == "time"
    assert res.trades.iloc[0]["days"] == 40


def test_drawdown_halt_stops_all_trading(monkeypatch):
    res, _ = scripted(monkeypatch, [0.025, 0.025, 0.9] + [0.025] * 50)
    assert res.halted_on is not None
    assert len(res.trades) == 1
