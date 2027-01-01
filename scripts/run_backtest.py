"""Run the strategy and its variations on one period.

Usage: python scripts/run_backtest.py development
       python scripts/run_backtest.py holdout --final    (once, rules frozen)

Every run is written to results/<period>/runs.csv, good or bad.
"""
import argparse
import copy
import sys
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path

import numpy as np
import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

from pairs.backtest import run  # noqa: E402
from pairs.config import load_config, symbols  # noqa: E402
from pairs.data import load_prices  # noqa: E402
from pairs.metrics import summarize  # noqa: E402

VARIATIONS = {
    "baseline": {},
    "no costs": {"costs": {"slippage_bps": 0.0, "borrow_fee_annual": 0.0}},
    "double costs": {"costs": {"slippage_bps": 10.0, "borrow_fee_annual": 0.01}},
    "enter at 1.5": {"trading": {"entry_z": 1.5}},
    "enter at 2.5": {"trading": {"entry_z": 2.5}},
    "exit at 0.5": {"trading": {"exit_z": 0.5}},
    "stop at 3": {"trading": {"stop_z": 3.0}},
    "no stop": {"trading": {"stop_z": 1e9}},
    "half-year window": {"selection": {"lookback_days": 126}},
    "monthly refit": {"selection": {"refit_every_days": 21}},
    "no p-value filter": {"selection": {"max_pvalue": 1.01}},
}


def simulate(job):
    name, cfg, start, end = job
    names = symbols(cfg)
    res = run(load_prices(ROOT / "data" / "prices", names), cfg, start, end)
    t, base = res.trades, cfg["sizing"]["starting_equity"]
    row = {"run": name, **summarize(res.equity, base), "trades": len(t),
           "win_rate": (t["pnl"] > 0).mean() if len(t) else np.nan,
           "costs_paid": t["costs"].sum() if len(t) else 0.0,
           "avg_gross": (res.gross / res.equity).mean(),
           "halted_on": res.halted_on.date() if res.halted_on is not None else ""}
    return row, res


def shuffled_pairs(cfg, seed):
    """Same symbols, matched at random, never as one of the real pairs."""
    rng, names = np.random.default_rng(seed), symbols(cfg)
    real = {frozenset((p["a"], p["b"])) for p in cfg["pairs"]}
    while True:
        m = rng.permutation(names).reshape(-1, 2)
        if not any(frozenset(x) in real for x in m):
            return [{"a": a, "b": b, "why": "random"} for a, b in m.tolist()]


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("period", choices=["development", "validation", "holdout"])
    ap.add_argument("--only-baseline", action="store_true")
    ap.add_argument("--random", type=int, default=0, help="number of random-pair runs")
    ap.add_argument("--final", action="store_true")
    args = ap.parse_args()
    if args.period == "holdout" and not args.final:
        sys.exit("The holdout is looked at once. Add --final when the rules are frozen.")

    cfg = load_config()
    start, end = cfg["periods"][args.period]
    jobs = []
    for name, change in VARIATIONS.items():
        if args.only_baseline and name != "baseline":
            continue
        c = copy.deepcopy(cfg)
        for section, values in change.items():
            c[section].update(values)
        jobs.append((name, c, start, end))
    for seed in range(args.random):
        c = copy.deepcopy(cfg)
        c["pairs"] = shuffled_pairs(cfg, seed)
        jobs.append((f"random pairs {seed + 1}", c, start, end))

    with ProcessPoolExecutor() as pool:
        done = list(pool.map(simulate, jobs))
    table = pd.DataFrame([row for row, _ in done]).set_index("run")

    bench = cfg["data"]["benchmark"]
    spy = load_prices(ROOT / "data" / "prices", [bench])["adj_close"][bench]
    window = spy[start:end]
    before = spy[:start].iloc[-1] if spy.index[0] < pd.Timestamp(start) else window.iloc[0]
    table.loc[f"hold {bench}"] = pd.Series(summarize(window, before))

    out = ROOT / "results" / args.period
    out.mkdir(parents=True, exist_ok=True)
    table.to_csv(out / "runs.csv", float_format="%.5g")
    base = done[0][1]
    base.trades.to_csv(out / "baseline_trades.csv", index=False, float_format="%.2f")
    base.equity.rename("equity").to_csv(out / "baseline_equity.csv", index_label="date", float_format="%.2f")

    pd.set_option("display.width", 220, "display.max_columns", 30)
    print(table.round(4).to_string())
    if len(base.trades):
        print("\nBaseline by exit reason\n", base.trades.groupby("reason")["pnl"].agg(["count", "sum"]).round(0))
        print("\nBaseline by pair\n", base.trades.groupby("pair")["pnl"].agg(["count", "sum"]).round(0))
    print("\nPairs selected per refit:", [len(s) for _, s in base.selections])


if __name__ == "__main__":
    main()
