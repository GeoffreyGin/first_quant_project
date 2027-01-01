"""What the model sees. Every value uses prices up to and including that day."""
import numpy as np
import pandas as pd


def build_features(panel, ok):
    """ok: members usable that day. Returns {name: date-by-stock table of ranks},
    each rank scaled to run from -0.5 to 0.5 among that day's usable stocks."""
    close = panel["adj_close"]
    r = close.pct_change(fill_method=None)
    night = panel["adj_open"] / close.shift(1) - 1
    day = close / panel["adj_open"] - 1
    market = r.where(ok.shift(1, fill_value=False)).mean(axis=1)
    dollars = panel["close"] * panel["volume"]

    cov = r.mul(market, axis=0).rolling(126, min_periods=100).mean() \
        - r.rolling(126, min_periods=100).mean().mul(market.rolling(126, min_periods=100).mean(), axis=0)
    raw = {
        "return_1w": close / close.shift(5) - 1,
        "return_1m": close / close.shift(21) - 1,
        "return_3m": close / close.shift(63) - 1,
        "return_6m": close / close.shift(126) - 1,
        "return_12m_skip_1m": close.shift(21) / close.shift(252) - 1,
        "volatility_1m": r.rolling(21, min_periods=15).std(),
        "volatility_3m": r.rolling(63, min_periods=45).std(),
        "from_12m_high": close / close.rolling(252, min_periods=200).max() - 1,
        "volume_trend": dollars.rolling(5, min_periods=3).mean() / dollars.rolling(60, min_periods=40).mean(),
        "biggest_gain_1m": r.rolling(21, min_periods=15).max(),
        "overnight_1m": night.rolling(21, min_periods=15).sum(),
        "daytime_1m": day.rolling(21, min_periods=15).sum(),
        "market_sensitivity": cov.div(market.rolling(126, min_periods=100).var(), axis=0),
    }
    return {name: centred_rank(x.replace([np.inf, -np.inf], np.nan).where(ok)) for name, x in raw.items()}


def centred_rank(table):
    return table.rank(axis=1, pct=True) - 0.5


def forward_returns(panel, decisions):
    """Return from the open after each decision to the open after the next one.
    The last decision has no outcome yet and is left empty."""
    opens = panel["adj_open"]
    pos = opens.index.get_indexer(decisions)
    entry = opens.to_numpy()[np.minimum(pos + 1, len(opens) - 1)]
    out = np.full_like(entry, np.nan)
    out[:-1] = entry[1:] / entry[:-1] - 1
    return pd.DataFrame(out, decisions, opens.columns)
