"""Machine learning stock ranking, for live trading."""
from pathlib import Path

import joblib
import numpy as np
import pandas as pd
import sklearn

from ranking.backtest import choose, target_values
from ranking.features import build_features
from ranking.universe import load_config, load_members, member_mask, most_traded, usable

from .runner import Refused, bars_until

MODELS = Path(__file__).resolve().parents[2] / "models"
# 253 days before a stock counts, then 126 days of market average built from those.
SESSIONS_NEEDED = 253 + 127


def load_model(year, folder=MODELS):
    path = folder / f"ranking_{year}.joblib"
    if not path.exists():
        raise Refused(f"there is no model for {year}. Run scripts/train_ranking.py {year}")
    saved = joblib.load(path)
    if saved["sklearn"] != sklearn.__version__:
        raise Refused(f"the model needs scikit-learn {saved['sklearn']}, found {sklearn.__version__}")
    return saved


def score_day(panel, members, day, model, cfg):
    """Scores for that day's stocks and which of them may be traded."""
    days = panel["adj_close"].index
    u = cfg["universe"]
    ok = usable(panel, member_mask(members, days, panel["adj_close"].columns), u["min_history_days"])
    tradable = most_traded(panel, ok, u["size"], u["volume_days"]).loc[day]
    features = build_features(panel, ok)
    if list(features) != model["features"]:
        raise Refused("the model was trained on different inputs")
    x = np.column_stack([features[n].loc[day].to_numpy() for n in model["features"]])
    ready = ~np.isnan(x).any(axis=1)
    scores = pd.Series(np.nan, panel["adj_close"].columns)
    if ready.any():
        scores[ready] = model["model"].predict(x[ready])
    return scores, tradable


class RankingStrategy:
    name = "ranking"

    def __init__(self, cfg=None, members=None, model=None):
        self.cfg = cfg or load_config()
        self.members = load_members() if members is None else members
        self.model = model
        self.max_drawdown = self.cfg["live"]["max_drawdown_halt"]
        self.known = {s.replace("-", ".") for s in self.members["ticker"]}      # Alpaca's spelling

    def trades(self, symbol):
        return symbol in self.known

    def changes(self, api, day, now, equity, held):
        pf = self.cfg["portfolio"]
        # A decision on the last day of a year may use the model for the next one.
        same_year = (MODELS / f"ranking_{day.year}.joblib").exists()
        model = self.model or load_model(day.year if same_year else now.year)
        m = self.members
        current = m[(m["start"] <= day) & (m["end"] > day)]["ticker"].unique()
        if not 480 <= len(current) <= 520:
            raise Refused(f"the S&P 500 list has {len(current)} companies, which looks wrong")
        # Companies that left lately still count in the market average of past months.
        recent = m[(m["start"] <= day) & (m["end"] > day - pd.Timedelta(days=220))]["ticker"]
        symbols = sorted({s.replace("-", ".") for s in recent} | set(held))
        adjusted, raw = bars_until(api, symbols, day, now, int(SESSIONS_NEEDED * 1.6))
        yahoo = {s: s.replace(".", "-") for s in symbols}
        panel = {"adj_open": adjusted["open"], "adj_close": adjusted["close"], "open": raw["open"],
                 "close": raw["close"], "volume": raw["volume"]}
        panel = {k: v.rename(columns=yahoo) for k, v in panel.items()}
        if len(panel["adj_close"]) < SESSIONS_NEEDED:
            raise Refused("not enough price history")

        scores, tradable = score_day(panel, m, day, model, self.cfg)
        if tradable.sum() < self.cfg["universe"]["size"] or scores[tradable].notna().sum() < 90:
            raise Refused("too few stocks have complete prices")
        # A held stock with no price today keeps its last one, so it can still be sold.
        price = raw["close"].ffill().loc[day].rename(yahoo)
        have = pd.Series({yahoo[s]: q for s, q in held.items()}, dtype=float).reindex(price.index).fillna(0.0)
        if price[have > 0].isna().any():
            raise Refused("a held stock has no price")
        value = (have * price).fillna(0.0)
        chosen = choose(scores, tradable, list(have.index[have > 0]), pf["hold"], pf["keep_until_rank"])
        money = target_values(value.to_numpy(), price.index.get_indexer(chosen),
                              equity - value.sum(), pf["min_trade"])
        # Whole shares, rounded down so the account never borrows. Untouched
        # holdings keep their exact size.
        want = np.where(np.isclose(money, value), have, np.floor(money / price))
        change = pd.Series(np.nan_to_num(want - have), price.index)
        return {s.replace("-", "."): c for s, c in change.items() if c}
