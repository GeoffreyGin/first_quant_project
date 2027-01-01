import numpy as np
import pandas as pd
import pytest

from ranking.backtest import choose, run
from ranking.features import build_features, forward_returns
from ranking.model import walk_forward
from ranking.universe import load_config, load_members, member_mask, most_traded, usable
from trend.backtest import decision_days

CFG = load_config()
DAYS = pd.bdate_range("2004-01-01", "2012-12-31")
SYMS = [f"S{i:02d}" for i in range(30)]
ALL = pd.DataFrame(True, DAYS, SYMS)
DECISIONS = DAYS[decision_days(DAYS, "weekly")]


def panel(seed=0, signal=0.0):
    """Random stocks. With signal > 0, last week's losers beat next week."""
    rng = np.random.default_rng(seed)
    r = rng.normal(0.0003, 0.01, (len(DAYS), 30))
    for i in range(5, len(DAYS)):
        past = r[i - 5:i].sum(0)
        r[i] -= signal * (past - past.mean())
    c = pd.DataFrame(50 * np.exp(np.cumsum(r, 0)), DAYS, SYMS)
    o = c.shift(1).bfill() * np.exp(rng.normal(0, 0.002, c.shape))
    return {"close": c, "open": o, "adj_close": c, "adj_open": o,
            "volume": pd.DataFrame(rng.integers(1e5, 1e6, c.shape).astype(float), DAYS, SYMS)}


def score(p, kind="trees"):
    ok = ALL & (p["adj_close"].notna().rolling(253).sum() >= 248)
    cfg = {**CFG, "model": {**CFG["model"], "min_samples_leaf": 100}}
    return walk_forward(build_features(p, ok), forward_returns(p, DECISIONS), DECISIONS, 2011, 2012, cfg, kind)[0]


def correlation(p, s):
    f = forward_returns(p, DECISIONS)["2011":]
    return s["2011":].corrwith(f, axis=1, method="spearman").mean()


def test_finds_a_real_pattern_but_not_one_in_noise():
    real, noise = panel(1, signal=0.1), panel(1)
    assert correlation(real, score(real)) > 0.1
    assert abs(correlation(noise, score(noise))) < 0.05


def test_changing_the_future_does_not_change_scores():
    a = panel(2)
    cut = pd.Timestamp("2011-06-30")
    b = {k: v.copy() for k, v in a.items()}
    shock = np.random.default_rng(9).uniform(0.5, 1.5, (int((DAYS > cut).sum()), 30))
    for k in b:
        b[k].loc[DAYS > cut] *= shock
    sa, sb = score(a), score(b)
    pd.testing.assert_frame_equal(sa["2011":cut], sb["2011":cut])
    assert not sa["2012":].equals(sb["2012":])


def test_training_never_uses_an_outcome_before_it_is_known():
    a = panel(3)
    first = DECISIONS[DECISIONS.year == 2011][0]
    outcomes = forward_returns(a, DECISIONS)
    k = DECISIONS.get_loc(first)
    changed = outcomes.copy()
    changed.iloc[k - 1:] = 99 * np.random.default_rng(0).random(changed.iloc[k - 1:].shape)
    f = build_features(a, ALL)
    one = walk_forward(f, outcomes, DECISIONS, 2011, 2011, CFG)[0]
    two = walk_forward(f, changed, DECISIONS, 2011, 2011, CFG)[0]
    pd.testing.assert_frame_equal(one, two)


def test_forward_return_is_next_open_to_next_open():
    p = panel()
    f = forward_returns(p, DECISIONS)
    i, j = DAYS.get_loc(DECISIONS[10]) + 1, DAYS.get_loc(DECISIONS[11]) + 1
    o = p["adj_open"]["S00"]
    assert f["S00"].iloc[10] == pytest.approx(o.iloc[j] / o.iloc[i] - 1)
    assert f.iloc[-1].isna().all()


def test_held_stock_is_kept_until_it_ranks_too_low():
    s = pd.Series(np.arange(10.0, 0, -1), list("ABCDEFGHIJ"))
    yes = pd.Series(True, s.index)
    assert choose(s, yes, [], 2, 4) == ["A", "B"]
    assert set(choose(s, yes, ["D", "E"], 2, 4)) == {"D", "A"}
    assert choose(s, yes & (s.index != "A"), [], 2, 4) == ["B", "C"]


def test_simulation_matches_hand_calculation():
    p = panel()
    d = DECISIONS[DECISIONS.year == 2011]
    cfg = {**CFG, "portfolio": {**CFG["portfolio"], "min_trade": 0.0}}
    res = run(p, d[:1], lambda day, held: ["S00", "S01"], cfg, d[0], DAYS[-1])
    t = DAYS.get_loc(d[0]) + 1
    o, c = p["adj_open"], p["adj_close"]
    growth = np.mean([c[s].iloc[-1] / o[s].iloc[t] for s in ("S00", "S01")])
    assert res.equity.iloc[-1] == pytest.approx(100_000 * growth - 50, rel=1e-6)
    assert res.costs == pytest.approx(50)


def test_stock_that_stops_trading_is_sold_at_its_last_price():
    p = panel()
    gone = DAYS.get_loc(DECISIONS[DECISIONS.year == 2011][0]) + 3
    for k in p:
        p[k].iloc[gone:, 0] = np.nan
    d = DECISIONS[DECISIONS.year == 2011]
    res = run(p, d, lambda day, held: ["S00"] if day == d[0] else [], CFG, d[0], DAYS[-1])
    last, entry = p["adj_close"]["S00"].iloc[gone - 1], p["adj_open"]["S00"].iloc[gone - 2]
    assert res.equity.iloc[-1] == pytest.approx(100_000 * last / entry, rel=2e-3)


def test_membership_is_judged_on_the_day():
    m = load_members()
    days = pd.to_datetime(["2013-12-20", "2013-12-23", "2022-06-08", "2022-06-10"])
    assert list(member_mask(m, days, ["META"])["META"]) == [False, True, True, True]


def test_universe_size_and_history_rule():
    p = panel()
    p["adj_close"].iloc[:2000, 0] = np.nan
    ok = usable(p, ALL, 253)
    assert not ok["S00"].iloc[2100] and ok["S00"].iloc[2260]
    assert (most_traded(p, ok, 10, 60).sum(axis=1).iloc[300:] == 10).all()
