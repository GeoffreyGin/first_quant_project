"""Run the trend strategy and its comparisons on one period.

Usage: python scripts/run_trend.py development
       python scripts/run_trend.py validation --only-baseline
       python scripts/run_trend.py holdout --only-baseline --final   (once)

Every run is written to results/trend_<period>/runs.csv, good or bad.
"""
import argparse
import copy
import sys
from pathlib import Path

import numpy as np
import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

from pairs.data import load_prices  # noqa: E402
from pairs.metrics import summarize  # noqa: E402
from trend.backtest import run  # noqa: E402
from trend.strategy import base_weights, load_config, trend_scores  # noqa: E402

# The comparison keeps the same funds and weights but ignores the trend. It has no
# 20% safety halt, because being locked in cash for years would flatter the strategy.
NO_TREND = {"signal": {"lookbacks": []}, "risk": {"max_drawdown_halt": 9.9}}
VARIATIONS = {
    "no costs": {"costs": {"slippage_bps": 0.0}},
    "double costs": {"costs": {"slippage_bps": 10.0}},
    "4x costs": {"costs": {"slippage_bps": 20.0}},
    "3 months only": {"signal": {"lookbacks": [63]}},
    "6 months only": {"signal": {"lookbacks": [126]}},
    "12 months only": {"signal": {"lookbacks": [252]}},
    "monthly decisions": {"schedule": {"rebalance": "monthly"}},
    "20-day volatility": {"sizing": {"vol_days": 20}},
    "120-day volatility": {"sizing": {"vol_days": 120}},
}


def changed(cfg, change):
    c = copy.deepcopy(cfg)
    for section, values in change.items():
        c[section].update(values)
    return c


def scrambled_timing(cfg, closes, start, end, seed):
    """Real trend scores, moved to the wrong dates. Same weights, same amount of
    trading, no timing skill."""
    days = closes.index
    lo, hi = days.searchsorted(pd.Timestamp(start)) - 1, days.searchsorted(pd.Timestamp(end), "right")
    arr, look = closes.to_numpy(), cfg["signal"]["lookbacks"]
    scores = np.array([trend_scores(arr[:t + 1], look) for t in range(lo, hi)])
    shift = np.random.default_rng(seed).integers(252, len(scores) - 252)
    scores = np.roll(scores, shift, axis=0)
    s = cfg["sizing"]
    return lambda t, c: base_weights(c, s["vol_days"], s["max_weight"]) * scores[t - lo]


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("period", choices=["development", "validation", "holdout"])
    ap.add_argument("--only-baseline", action="store_true")
    ap.add_argument("--scrambled", type=int, default=0)
    ap.add_argument("--final", action="store_true")
    args = ap.parse_args()
    if args.period == "holdout" and not args.final:
        sys.exit("The holdout is looked at once. Add --final when the rules are frozen.")

    cfg = load_config()
    folder = ROOT / "data" / cfg["data"]["folder"]
    prices = load_prices(folder, list(cfg["funds"]))
    closes = prices["adj_close"]
    start, end = cfg["periods"][args.period]
    rate = pd.read_csv(folder / "cash_rate.csv", index_col="date", parse_dates=True)["percent"]
    cash = (rate / 100 / 252).reindex(closes.index).ffill()[start:end]
    base = cfg["sizing"]["starting_equity"]

    def row(res):
        years = len(res.equity) / 252
        return {**summarize(res.equity, base, cash), "trades_per_year": res.trades / years,
                "turnover_per_year": res.traded_value / res.equity.mean() / years,
                "avg_invested": res.weights.sum(axis=1).mean(), "costs_paid": res.costs,
                "halted_on": res.halted_on.date() if res.halted_on is not None else ""}

    main_run = run(prices, cfg, start, end)
    always = run(prices, changed(cfg, NO_TREND), start, end)
    rows = {"baseline": row(main_run), "always invested": row(always)}
    if not args.only_baseline:
        for name, change in VARIATIONS.items():
            rows[name] = row(run(prices, changed(cfg, change), start, end))
    table = pd.DataFrame(rows).T

    bench = closes[cfg["data"]["benchmark"]]
    before = bench[bench.index < pd.Timestamp(start)].iloc[-1]
    spy = summarize(bench[start:end], before, cash)
    table.loc["hold SPY"] = pd.Series(spy)

    out = ROOT / "results" / f"trend_{args.period}"
    out.mkdir(parents=True, exist_ok=True)
    table.to_csv(out / "runs.csv", float_format="%.5g")
    curves = pd.DataFrame({"trend": main_run.equity, "always_invested": always.equity,
                           "spy": bench[start:end] / before * base})
    curves.to_csv(out / "equity.csv", index_label="date", float_format="%.2f")

    pd.set_option("display.width", 250, "display.max_columns", 30)
    print(table.infer_objects().round(3).to_string())
    first = pd.DataFrame(base, [pd.Timestamp(start)], curves.columns)
    yearly = pd.concat([first, curves]).groupby(lambda d: d.year).last()
    yearly.loc[pd.Timestamp(start).year - 1] = base
    print("\nReturn by year\n", yearly.sort_index().pct_change().dropna().mul(100).round(1))
    sharpe, worst = rows["baseline"]["sharpe"], rows["baseline"]["max_drawdown"]
    print("\nPass mark 1, Sharpe at least always invested:", sharpe >= rows["always invested"]["sharpe"])
    print("Pass mark 2, worst drop under half of SPY's:", worst > spy["max_drawdown"] / 2)
    if args.scrambled:
        got = [summarize(run(prices, cfg, start, end, scrambled_timing(cfg, closes, start, end, s)).equity,
                         base, cash)["sharpe"] for s in range(args.scrambled)]
        print(f"Scrambled timing: Sharpe averages {np.mean(got):.2f}, "
              f"real timing beats {np.mean(sharpe > np.array(got)):.0%} of {args.scrambled}")


if __name__ == "__main__":
    main()
