"""Trend-following on 8 ETFs, for live trading."""
import numpy as np

from trend.strategy import history_needed, load_config, target_shares, target_weights

from .runner import Refused, bars_until


class TrendStrategy:
    name = "trend"

    def __init__(self, cfg=None):
        self.cfg = cfg or load_config()
        self.max_drawdown = self.cfg["risk"]["max_drawdown_halt"]
        if self.cfg["schedule"]["rebalance"] != "weekly":
            raise Refused("live trading supports weekly decisions only")

    def trades(self, symbol):
        return symbol in self.cfg["funds"]

    def changes(self, api, day, now, equity, held):
        funds, need = list(self.cfg["funds"]), history_needed(self.cfg)
        adjusted, raw = bars_until(api, funds, day, now, int(need * 1.6))
        window, price = adjusted["close"].iloc[-need:], raw["close"].loc[day]
        if len(window) < need or window.isna().any().any() or price.isna().any():
            raise Refused("price history has gaps")
        have = np.array([held.get(s, 0.0) for s in funds])
        want = target_shares(target_weights(window.to_numpy(), self.cfg), equity,
                             price.to_numpy(), have, self.cfg["sizing"]["min_trade"])
        return dict(zip(funds, want - have))
