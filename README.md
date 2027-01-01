# ETF trend-following: backtest to live paper trading

Holds 8 ETFs across stocks, bonds, real estate, gold and commodities only while they
are rising, then will run the same rules on live prices in a practice account.

**Status:** passed its pre-set mark on 2007 to 2019 and on 2020 to 2022. The final
test on 2023 to 2026 and live paper trading come next.

| 2007 to 2019, after costs | Trend | Same funds, always invested | Hold SPY |
|---|---|---|---|
| Return per year | 4.7% | 5.9% | 8.9% |
| Sharpe ratio | 0.74 | 0.64 | 0.49 |
| Worst drop | -6.9% | -21.8% | -55.2% |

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

## First attempt: pairs trading

The project began with pairs trading, which [lost money in testing](docs/results_development.md)
and was dropped. Its [rules](docs/strategy_rules.md) and code are kept in `src/pairs`.

This is a learning project, not investment advice.
