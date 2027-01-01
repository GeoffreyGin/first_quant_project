# Ranking US stocks with machine learning

A model scores the 100 most-traded S&P 500 stocks each week from price and volume
patterns, and holds the top 20. This repository also keeps the two simpler strategies
tried before it, which failed their tests.

**Status:** promising, not proven. It passed every pre-set mark on 2011 to 2019, then
just missed one of three on 2020 to 2026. Live trading on simulated money comes next.

| 2020 to 2026, after costs | Machine learning | Same 100 stocks, held equally |
|---|---|---|
| Return per year | 19.3% | 14.3% |
| Sharpe ratio | 0.67 | 0.60 |
| Worst drop | -35.8% | -34.3% |

Part of the lead comes from taking more market risk, and the rest could still be luck.
The [results page](docs/ranking_results.md) explains why.

| Strategy | Rules | Results | Outcome |
|---|---|---|---|
| Machine learning ranking | [rules](docs/ranking_rules.md) | [results](docs/ranking_results.md) | Just missed its mark |
| ETF trend-following | [rules](docs/trend_rules.md) | [results](docs/trend_results.md) | Failed its final test |
| Pairs trading | [rules](docs/strategy_rules.md) | [results](docs/results_development.md) | Lost money |

Each set of rules was committed before its first test.

## Run it

```
pip install -e ".[dev]"
pytest
python scripts/download_prices.py trend      # includes the Treasury bill rate
python scripts/download_ranking.py           # about 950 tickers, several minutes
python scripts/run_ranking.py development
```

Price files are saved in `data/`, which is not committed. Never commit API keys.

## Live trading with simulated money

[A scheduled job](.github/workflows/live.yml) checks the account after each US trading
day and queues orders once a week. It uses the same decision code as the backtest and
can only reach Alpaca's paper API. Replaying September to December 2026 through the
live code gave the same holdings as the backtest in all 17 weeks.

1. Open a free Alpaca account and create **paper trading** API keys.
2. In this repository, under Settings > Secrets and variables > Actions, add the secrets
   `ALPACA_KEY_ID` and `ALPACA_SECRET_KEY`.
3. In the Actions tab, run "Live paper trading" by hand with the box ticked. This is a
   practice run that lists the orders it would place.
4. To start, add the variable `TRADING_ENABLED` with the value `true`, then repeat step 3.

To stop, set `TRADING_ENABLED` to `false`. Records are saved in `live/`.

- **Differences from the backtest:** whole shares only, and everything is sold if the
  account falls 40% from its peak.
- **Each January:** change `end` in `config/ranking.toml`, delete `data/ranking`, run
  `scripts/download_ranking.py`, then `scripts/train_ranking.py <year>`, and commit the new
  model. The job refuses to trade without a model for the current year.
- **To run trend-following instead:** sell all positions, then set the variable
  `STRATEGY` to `trend`.

This is a learning project, not investment advice.
