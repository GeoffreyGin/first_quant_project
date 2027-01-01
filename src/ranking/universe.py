"""Which stocks could have been traded on each day."""
import tomllib
from pathlib import Path

import numpy as np
import pandas as pd

ROOT = Path(__file__).resolve().parents[2]


def load_config(path=ROOT / "config" / "ranking.toml"):
    with open(path, "rb") as f:
        return tomllib.load(f)


def load_members(path=ROOT / "universe" / "sp500_members.csv"):
    m = pd.read_csv(path, keep_default_na=False)
    m["start"] = pd.to_datetime(m["start"])
    m["end"] = pd.to_datetime(m["end"].replace("", "2262-01-01"))
    return m


def load_panel(folder):
    return {c: pd.read_pickle(folder / f"{c}.pkl")
            for c in ("open", "close", "adj_open", "adj_close", "volume")}


def member_mask(members, days, symbols):
    """True where a symbol was in the index that day (the end day is excluded)."""
    mask = pd.DataFrame(False, days, symbols)
    for m in members.itertuples():
        if m.ticker in mask.columns:
            mask.loc[(days >= m.start) & (days < m.end), m.ticker] = True
    return mask


def usable(panel, mask, min_history):
    """Members with a price today and enough price history to judge."""
    have = panel["adj_close"].notna()
    return mask & have & (have.rolling(min_history).sum() >= min_history - 5)


def most_traded(panel, ok, size, volume_days):
    dollars = (panel["close"] * panel["volume"]).rolling(volume_days, min_periods=volume_days // 2).median()
    rank = dollars.where(ok).rank(axis=1, ascending=False, method="first")
    return rank <= size
