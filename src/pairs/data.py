"""Download, adjust and check daily prices.

Prices come from Yahoo Finance's chart endpoint. It is unofficial and meant for
personal use, so the downloaded files stay out of the repository.
"""
import time
from datetime import date, datetime, timedelta, timezone

import numpy as np
import pandas as pd
import requests

URL = "https://query1.finance.yahoo.com/v8/finance/chart/{symbol}"
COLUMNS = ["open", "high", "low", "close", "volume", "adj_close"]


def fetch_daily(symbol, start, end, session=None, retries=4):
    """Daily bars for start..end inclusive, as returned by the source."""
    def ts(d):
        return int(datetime(d.year, d.month, d.day, tzinfo=timezone.utc).timestamp())

    params = {
        "period1": ts(date.fromisoformat(start)),
        "period2": ts(date.fromisoformat(end) + timedelta(days=1)),
        "interval": "1d",
        "events": "div,splits",
    }
    session = session or requests.Session()
    for attempt in range(retries):
        try:
            r = session.get(URL.format(symbol=symbol), params=params, timeout=30,
                            headers={"User-Agent": "Mozilla/5.0"})
        except requests.ConnectionError:
            if attempt == retries - 1:
                raise
            time.sleep(2 ** (attempt + 1))
            continue
        if (r.status_code == 429 or r.status_code >= 500) and attempt < retries - 1:
            time.sleep(2 ** (attempt + 1))
            continue
        r.raise_for_status()
        return parse_chart(r.json())


def parse_chart(payload):
    result = payload["chart"]["result"][0]
    quote = result["indicators"]["quote"][0]
    df = pd.DataFrame({c: quote[c] for c in COLUMNS[:5]}, dtype=float)
    df["adj_close"] = np.array(result["indicators"]["adjclose"][0]["adjclose"], dtype=float)
    stamps = pd.to_datetime(result["timestamp"], unit="s", utc=True)
    df.index = stamps.tz_convert(result["meta"]["exchangeTimezoneName"]).tz_localize(None).normalize()
    df.index.name = "date"
    return df


def adjust(df):
    """Put the open on the same dividend- and split-adjusted scale as adj_close.

    Signals use adjusted closes and fills use adjusted opens, so they must match.
    """
    out = df.copy()
    out["adj_open"] = out["open"] * out["adj_close"] / out["close"]
    return out


def check_prices(frames, start, end, max_daily_move=0.25):
    """Return (errors, warnings). Errors mean the data must not be used."""
    errors, warnings = [], []
    calendar = pd.DatetimeIndex([])
    for df in frames.values():
        calendar = calendar.union(df.index)
    for sym, df in frames.items():
        if df.empty:
            errors.append(f"{sym}: no data")
            continue
        if df.index.has_duplicates or not df.index.is_monotonic_increasing:
            errors.append(f"{sym}: dates are duplicated or out of order")
        prices = df[["open", "high", "low", "close", "adj_close"]]
        bad = prices.isna().any(axis=1) | (prices <= 0).any(axis=1)
        if bad.any():
            errors.append(f"{sym}: {int(bad.sum())} rows with missing or non-positive prices")
        # Holidays and weekends can push the first or last bar by a few days.
        if df.index[0] > pd.Timestamp(start) + pd.Timedelta(days=7):
            errors.append(f"{sym}: history starts late ({df.index[0].date()})")
        if df.index[-1] < pd.Timestamp(end) - pd.Timedelta(days=7):
            errors.append(f"{sym}: history ends early ({df.index[-1].date()})")
        missing = calendar.difference(df.index)
        if len(missing):
            errors.append(f"{sym}: {len(missing)} days missing that other symbols have")
        moves = df["adj_close"].pct_change(fill_method=None).abs()
        for day, move in moves[moves > max_daily_move].items():
            warnings.append(f"{sym}: {move:.0%} move on {day.date()}, check it is real")
        if (df["volume"] == 0).any():
            warnings.append(f"{sym}: {int((df['volume'] == 0).sum())} days with zero volume")
    return errors, warnings


def load_prices(folder, names):
    """Read saved files into date-by-symbol tables."""
    frames = {s: pd.read_csv(folder / f"{s}.csv", index_col="date", parse_dates=True)
              for s in names}
    return {col: pd.DataFrame({s: f[col] for s, f in frames.items()})
            for col in ("adj_open", "adj_close", "open", "close")}
