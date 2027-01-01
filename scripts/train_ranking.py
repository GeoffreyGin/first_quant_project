"""Train the stock ranking model for one year of live trading.

Usage: python scripts/train_ranking.py 2027
Run scripts/download_ranking.py first, with the newest data. Uses the same
training rule as the backtest: only outcomes known before the year's first decision.
"""
import sys
from pathlib import Path

import joblib
import pandas as pd
import sklearn

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

from ranking.features import build_features, forward_returns  # noqa: E402
from ranking.model import fit  # noqa: E402
from ranking.universe import load_config, load_members, load_panel, member_mask, usable  # noqa: E402
from trend.backtest import decision_days  # noqa: E402


def main(year):
    cfg = load_config()
    panel = load_panel(ROOT / "data" / cfg["data"]["folder"])
    panel = {k: v[:f"{year - 1}-12-31"] for k, v in panel.items()}
    days = panel["adj_close"].index
    if days[-1] < pd.Timestamp(f"{year - 1}-12-20"):
        sys.exit(f"Prices stop at {days[-1].date()}. Update [data] end and download again.")
    decisions = days[decision_days(days, "weekly")]
    ok = usable(panel, member_mask(load_members(), days, panel["adj_close"].columns),
                cfg["universe"]["min_history_days"])
    features, outcomes = build_features(panel, ok), forward_returns(panel, decisions)
    started = decisions >= pd.Timestamp(cfg["model"]["first_training_date"])
    # The newest decision has no outcome yet, so fit() drops it by itself.
    model, rows = fit(features, outcomes, decisions, started.nonzero()[0], cfg)
    path = ROOT / "models" / f"ranking_{year}.joblib"
    path.parent.mkdir(exist_ok=True)
    joblib.dump({"model": model, "features": list(features), "sklearn": sklearn.__version__,
                 "prices_until": str(days[-1].date()), "examples": rows}, path, compress=3)
    print(f"Trained on {rows:,} examples with prices to {days[-1].date()}, saved {path.name}")


if __name__ == "__main__":
    if len(sys.argv) != 2 or not sys.argv[1].isdigit():
        sys.exit(__doc__)
    main(int(sys.argv[1]))
