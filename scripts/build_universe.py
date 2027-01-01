"""Turn the fja05680/sp500 membership history into universe/sp500_members.csv.

Usage: python scripts/build_universe.py path/to/sp500/clone

Each row is a spell in the index under the ticker that Yahoo uses today, so
Facebook's years before 2022 point at META.
"""
import sys
from pathlib import Path

import pandas as pd

ROOT = Path(__file__).resolve().parents[1]


def main(src):
    src = Path(src)
    spells = pd.read_csv(src / "S&P 500 Ticker Intervals.csv", keep_default_na=False)
    changes = pd.read_csv(src / "inputs" / "sp500_changes.csv", keep_default_na=False)
    renames = changes[(changes["action"] == "remove") & (changes["reason"] == "rename")]
    renames = {t: list(zip(g["date"], g["related"])) for t, g in renames.groupby("ticker")}

    def latest(ticker, date):
        """Follow renames on or after date until there are none left."""
        for _ in range(20):
            later = sorted(x for x in renames.get(ticker, []) if x[0] >= date)
            if not later:
                return ticker
            date, ticker = later[0]
            date = str((pd.Timestamp(date) + pd.Timedelta(days=1)).date())
        raise ValueError(f"rename loop at {ticker}")

    # Only an interval that ends in a rename should follow it.
    ended = {(t, d) for t, xs in renames.items() for d, _ in xs}
    out = pd.DataFrame({
        "ticker": [(latest(t, e) if (t, e) in ended else t).replace(".", "-")
                   for t, e in zip(spells["ticker"], spells["end_date"])],
        "listed_as": spells["ticker"], "company": spells["company"],
        "start": spells["start_date"], "end": spells["end_date"]})
    out = out[(out["end"] == "") | (out["end"] >= "2005-01-01")].sort_values(["ticker", "start"])
    path = ROOT / "universe" / "sp500_members.csv"
    out.to_csv(path, index=False)
    print(f"{len(out)} spells, {out['ticker'].nunique()} tickers, saved to {path}")


if __name__ == "__main__":
    main(sys.argv[1])
