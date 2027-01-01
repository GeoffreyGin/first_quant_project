"""Run the stock ranking strategy and its comparisons on one period.

Usage: python scripts/run_ranking.py development
       python scripts/run_ranking.py confirmation --final    (once, rules frozen)

Every run is written to results/ranking_<period>/runs.csv, good or bad.
"""
import copy
import sys
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path

import numpy as np
import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

from pairs.metrics import summarize  # noqa: E402
from ranking.backtest import choose, run  # noqa: E402
from ranking.features import build_features, forward_returns  # noqa: E402
from ranking.model import walk_forward  # noqa: E402
from ranking.universe import load_config, load_members, load_panel, member_mask, most_traded, usable  # noqa: E402
from trend.backtest import decision_days  # noqa: E402


def changed(cfg, **sections):
    c = copy.deepcopy(cfg)
    for k, v in sections.items():
        c[k].update(v)
    return c


def simulate(job):
    name, panel, decisions, scores, tradable, cfg, start, end = job
    if scores is None:
        pick = lambda d, held: list(tradable.columns[tradable.loc[d]])
    else:
        pf = cfg["portfolio"]
        pick = lambda d, held: choose(scores.loc[d], tradable.loc[d], held, pf["hold"], pf["keep_until_rank"])
    return name, run(panel, decisions, pick, cfg, start, end)


def main():
    if len(sys.argv) < 2 or sys.argv[1] not in ("development", "confirmation"):
        sys.exit(__doc__)
    period = sys.argv[1]
    if period == "confirmation" and "--final" not in sys.argv:
        sys.exit("This period is run once. Add --final when the rules are frozen.")
    cfg = load_config()
    start, end = cfg["periods"][period]
    panel = load_panel(ROOT / "data" / cfg["data"]["folder"])
    # Nothing after the period is even loaded into the run.
    panel = {k: v[:end] for k, v in panel.items()}
    days = panel["adj_close"].index
    decisions = days[decision_days(days, "weekly")]
    u = cfg["universe"]
    ok = usable(panel, member_mask(load_members(), days, panel["adj_close"].columns), u["min_history_days"])
    tradable = most_traded(panel, ok, u["size"], u["volume_days"]).loc[decisions]
    features = build_features(panel, ok)
    outcomes = forward_returns(panel, decisions)

    y0, y1 = pd.Timestamp(start).year, pd.Timestamp(end).year
    # Start a year early where possible, so the last decision before the period has scores.
    trees, models = walk_forward(features, outcomes, decisions, y0 - 1, y1, cfg)
    linear, _ = walk_forward(features, outcomes, decisions, y0 - 1, y1, cfg, "linear")
    momentum = features["return_12m_skip_1m"].loc[decisions]

    jobs = [("machine learning", trees, cfg), ("all 100 stocks", None, cfg), ("12-month return", momentum, cfg)]
    if period == "development":
        jobs += [
            ("linear model", linear, cfg),
            ("no costs", trees, changed(cfg, costs={"slippage_bps": 0.0})),
            ("double costs", trees, changed(cfg, costs={"slippage_bps": 10.0})),
            ("hold 10", trees, changed(cfg, portfolio={"hold": 10, "keep_until_rank": 20})),
            ("hold 30", trees, changed(cfg, portfolio={"hold": 30, "keep_until_rank": 50})),
            ("no keep rule", trees, changed(cfg, portfolio={"keep_until_rank": 20})),
            ("worst 20 instead", -trees, cfg),
        ]
    # Ship only the columns ever traded, which keeps the workers light.
    cols = tradable.columns[tradable.any()]
    small = {k: panel[k][cols] for k in ("adj_open", "adj_close")}
    args = [(n, small, decisions, None if s is None else s[cols], tradable[cols], c, start, end) for n, s, c in jobs]
    with ProcessPoolExecutor(4) as pool:
        results = dict(pool.map(simulate, args))

    base = cfg["portfolio"]["starting_equity"]
    average = results["all 100 stocks"].equity.pct_change()
    rate = pd.read_csv(ROOT / "data" / "trend" / "cash_rate.csv", index_col="date", parse_dates=True)["percent"]
    cash = (rate / 100 / 252).reindex(days).ffill()[start:end]
    rows = {}
    for name, res in results.items():
        gap = res.equity.pct_change() - average
        years = len(res.equity) / 252
        rows[name] = {**summarize(res.equity, base, cash),
                      "excess_per_year": gap.mean() * 252,
                      "information_ratio": gap.mean() / gap.std() * np.sqrt(252) if gap.std() > 0 else np.nan,
                      "turnover_per_year": res.traded_value / res.equity.mean() / years}
    table = pd.DataFrame(rows).T

    # Does a higher score go with a higher return among the 100, week by week?
    use = decisions[(decisions >= start) & (decisions <= end)][:-1]
    fwd = outcomes.where(tradable)
    ic = pd.DataFrame({n: s.where(tradable).loc[use].corrwith(fwd.loc[use], axis=1, method="spearman")
                       for n, s in (("trees", trees), ("linear", linear), ("12-month return", momentum))})

    out = ROOT / "results" / f"ranking_{period}"
    out.mkdir(parents=True, exist_ok=True)
    table.to_csv(out / "runs.csv", float_format="%.5g")
    curves = pd.DataFrame({n: r.equity for n, r in results.items()})
    curves.to_csv(out / "equity.csv", index_label="date", float_format="%.2f")

    pd.set_option("display.width", 250, "display.max_columns", 30)
    print(table.round(3).to_string())
    print("\nRank correlation of score and next week's return\n",
          pd.DataFrame({"average": ic.mean(), "t-stat": ic.mean() / ic.std() * np.sqrt(len(ic))}).round(4))
    main3 = curves[["machine learning", "all 100 stocks", "12-month return"]]
    yearly = pd.concat([pd.DataFrame(base, [pd.Timestamp(f"{y0 - 1}-12-31")], main3.columns), main3])
    print("\nReturn by year\n", yearly.groupby(yearly.index.year).last().pct_change().dropna().mul(100).round(1))
    ml, avg, mom = (rows[n] for n in main3.columns)
    print("\nPass mark 1, Sharpe above all 100 stocks:", ml["sharpe"] > avg["sharpe"])
    print("Pass mark 2, Sharpe above 12-month return:", ml["sharpe"] > mom["sharpe"])
    print("Pass mark 3, information ratio at least 0.5:", ml["information_ratio"] >= 0.5)


if __name__ == "__main__":
    main()
