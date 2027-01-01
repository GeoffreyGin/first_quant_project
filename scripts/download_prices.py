"""Download price history for every symbol in config/strategy.toml.

Usage: python scripts/download_prices.py
"""
import sys
from pathlib import Path

import requests

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

from pairs.config import load_config, symbols  # noqa: E402
from pairs.data import adjust, check_prices, fetch_daily  # noqa: E402


def main():
    cfg = load_config()
    start, end = cfg["data"]["start"], cfg["data"]["end"]
    out = ROOT / "data" / "prices"
    session, frames = requests.Session(), {}
    for sym in symbols(cfg) + [cfg["data"]["benchmark"]]:
        frames[sym] = adjust(fetch_daily(sym, start, end, session))
        print(f"{sym:5} {len(frames[sym])} days")

    errors, warnings = check_prices(frames, start, end)
    for w in warnings:
        print("WARNING", w)
    for e in errors:
        print("ERROR  ", e)
    if errors:
        sys.exit("Data checks failed, nothing saved.")
    out.mkdir(parents=True, exist_ok=True)
    for sym, df in frames.items():
        df.to_csv(out / f"{sym}.csv")
    print(f"Saved {len(frames)} files to {out}")


if __name__ == "__main__":
    main()
