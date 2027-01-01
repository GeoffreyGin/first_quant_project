"""Summary numbers for an equity curve."""
import numpy as np


def summarize(equity, start_value, cash_return=0.0):
    """cash_return: daily T-bill return, subtracted in the Sharpe ratio."""
    r = equity.pct_change()
    r.iloc[0] = equity.iloc[0] / start_value - 1
    years = len(equity) / 252
    sd = r.std()
    sharpe = (r - cash_return).mean() / sd * np.sqrt(252) if sd > 0 else 0.0
    curve = np.r_[start_value, equity.to_numpy()]
    drawdown = (curve / np.maximum.accumulate(curve) - 1).min()
    return {"total_return": equity.iloc[-1] / start_value - 1,
            "annual_return": (equity.iloc[-1] / start_value) ** (1 / years) - 1,
            "annual_vol": sd * np.sqrt(252),
            "sharpe": sharpe,
            # Rough 95% margin of error, ignoring autocorrelation.
            "sharpe_margin": 1.96 * np.sqrt((1 + sharpe ** 2 / 2) / years),
            "max_drawdown": drawdown}
