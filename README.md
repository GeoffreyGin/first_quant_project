# ETF trend-following: backtest to live paper trading

Holds 8 ETFs across stocks, bonds, real estate, gold and commodities only while they
are rising, then will run the same rules on live prices in a practice account.

**Status:** passed its pre-set mark on 2007 to 2019 and 2020 to 2022, then failed it on
the final 2023 to 2026 test. It is being run on simulated money to compare live
trading with the backtest, not because it is expected to beat the market.

| 2023 to 2026, after costs | Trend | Same funds, always invested | Hold SPY |
|---|---|---|---|
| Return per year | 4.7% | 8.4% | 18.9% |
| Sharpe ratio | 0.05 | 0.47 | 0.91 |
| Worst drop | -6.0% | -8.5% | -18.8% |

It gives up return for much smaller losses. It does not beat the market on profit.

- [Rules and pass mark](docs/trend_rules.md), written before testing
- [Results and caveats](docs/trend_results.md)
- [Settings](config/trend.toml)

## Run it

```
pip install -e ".[dev]"
pytest
python scripts/download_prices.py trend
python scripts/run_trend.py development --scrambled 100
```

Price files are saved in `data/`, which is not committed. Never commit API keys.

## Run it live with simulated money

[A scheduled job](.github/workflows/live.yml) checks the account after each US trading
day and queues orders once a week. It uses the same decision code as the backtest and
can only reach Alpaca's paper API.

1. Open a free Alpaca account and create **paper trading** API keys.
2. In this repository, under Settings > Secrets and variables > Actions, add the secrets
   `ALPACA_KEY_ID` and `ALPACA_SECRET_KEY`.
3. In the Actions tab, run "Live paper trading" by hand with the box ticked. This is a
   dry run that lists the orders it would place.
4. To start, add the variable `TRADING_ENABLED` with the value `true`, then repeat step 3.

To stop, set `TRADING_ENABLED` to `false`. Daily account values are saved in `live/`.

## First attempt: pairs trading

The project began with pairs trading, which [lost money in testing](docs/results_development.md)
and was dropped. Its [rules](docs/strategy_rules.md) and code are kept in `src/pairs`.

This is a learning project, not investment advice.
