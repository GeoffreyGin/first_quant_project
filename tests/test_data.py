import numpy as np
import pandas as pd
import pytest

from pairs.data import adjust, check_prices, parse_chart

START, END = "2024-01-02", "2024-03-29"


def frame():
    idx = pd.bdate_range(START, END, name="date")
    p = pd.Series(100 + np.arange(len(idx)) * 0.1, index=idx)
    return pd.DataFrame({"open": p, "high": p + 1, "low": p - 1, "close": p,
                         "volume": 1000.0, "adj_close": p})


def test_clean_data_passes():
    assert check_prices({"A": frame(), "B": frame()}, START, END) == ([], [])


def test_problems_are_reported():
    gap = frame().drop(frame().index[10])
    nan = frame()
    nan.iloc[5, 0] = np.nan
    short = frame().iloc[20:]
    errors, _ = check_prices({"OK": frame(), "GAP": gap, "NAN": nan, "SHORT": short}, START, END)
    text = "\n".join(errors)
    assert "GAP: 1 days missing" in text
    assert "NAN: 1 rows" in text
    assert "SHORT: history starts late" in text
    assert "OK:" not in text


def test_large_move_is_a_warning():
    df = frame()
    df.iloc[30:, :4] *= 2
    df["adj_close"] = df["close"]
    errors, warnings = check_prices({"A": df}, START, END)
    assert not errors and len(warnings) == 1


def test_adjusted_open_keeps_intraday_return():
    df = frame()
    df["open"] = df["close"] * 0.99
    df["adj_close"] = df["close"] * 0.5
    out = adjust(df)
    assert (out["adj_close"] / out["adj_open"]).to_numpy() == pytest.approx(1 / 0.99)


def test_parse_uses_exchange_dates():
    # 14:30 UTC on 2024-01-02 is the New York open
    payload = {"chart": {"result": [{
        "meta": {"exchangeTimezoneName": "America/New_York"},
        "timestamp": [1704205800],
        "indicators": {"quote": [{"open": [1], "high": [2], "low": [1], "close": [2], "volume": [9]}],
                       "adjclose": [{"adjclose": [1.5]}]}}]}}
    df = parse_chart(payload)
    assert df.index[0] == pd.Timestamp("2024-01-02")
    assert df["adj_close"].iloc[0] == 1.5
