"""Download and check price history.

Usage: python scripts/download_prices.py trend
       python scripts/download_prices.py pairs
"""
import sys
from pathlib import Path

import requests

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

from pairs import config as pairs_config  # noqa: E402
from pairs.data import adjust, check_prices, fetch_daily  # noqa: E402
from trend import strategy  # noqa: E402


def main(which):
    if which == "trend":
        cfg = strategy.load_config()
        names, folder = list(cfg["funds"]), cfg["data"]["folder"]
    else:
        cfg = pairs_config.load_config()
        names, folder = pairs_config.symbols(cfg) + [cfg["data"]["benchmark"]], "prices"
    start, end = cfg["data"]["start"], cfg["data"]["end"]
    session = requests.Session()
    frames = {s: adjust(fetch_daily(s, start, end, session)) for s in names}

    errors, warnings = check_prices(frames, start, end)
    for w in warnings:
        print("WARNING", w)
    for e in errors:
        print("ERROR  ", e)
    if errors:
        sys.exit("Data checks failed, nothing saved.")
    if "cash_rate" in cfg["data"]:
        rate = fetch_daily(cfg["data"]["cash_rate"], start, end, session)["close"].dropna()
        frames["cash_rate"] = rate.to_frame("percent")
    out = ROOT / "data" / folder
    out.mkdir(parents=True, exist_ok=True)
    for sym, df in frames.items():
        df.to_csv(out / f"{sym}.csv")
    print(f"Saved {len(frames)} files to {out}, {len(frames[names[0]])} days each")


if __name__ == "__main__":
    if len(sys.argv) != 2 or sys.argv[1] not in ("trend", "pairs"):
        sys.exit(__doc__)
    main(sys.argv[1])
