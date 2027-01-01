"""Download prices for every S&P 500 member since 2005.

Usage: python scripts/download_ranking.py
Companies that no longer trade are often missing at the source. They are listed.
"""
import sys
import time
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

import pandas as pd
import requests

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

from pairs.data import adjust, fetch_daily  # noqa: E402
from ranking.universe import load_config, load_members  # noqa: E402


def main():
    cfg = load_config()
    out = ROOT / "data" / cfg["data"]["folder"]
    (out / "raw").mkdir(parents=True, exist_ok=True)
    start, end = cfg["data"]["start"], cfg["data"]["end"]

    def one(sym):
        path = out / "raw" / f"{sym}.csv"
        if path.exists():
            return sym, "cached"
        try:
            df = adjust(fetch_daily(sym, start, end))
        except requests.HTTPError as e:
            return sym, f"http {e.response.status_code}"
        except (KeyError, TypeError, IndexError):
            return sym, "no prices"
        finally:
            time.sleep(0.3)
        df = df[(df[["open", "close", "adj_close"]] > 0).all(axis=1)]
        df = df[~df.index.duplicated()]
        if df.empty:
            return sym, "no prices"
        df.to_csv(path)
        return sym, "ok"

    symbols = sorted(load_members()["ticker"].unique())
    with ThreadPoolExecutor(4) as pool:
        status = pd.Series(dict(pool.map(one, symbols)))
    print(status.value_counts().to_string())
    status.to_csv(out / "status.csv", header=["status"], index_label="ticker")

    have = status.index[status.isin(["ok", "cached"])]
    frames = {s: pd.read_csv(out / "raw" / f"{s}.csv", index_col="date", parse_dates=True) for s in have}
    for col in ("open", "close", "adj_open", "adj_close", "volume"):
        pd.DataFrame({s: f[col] for s, f in frames.items()}).sort_index().to_pickle(out / f"{col}.pkl")


if __name__ == "__main__":
    main()
