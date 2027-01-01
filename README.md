# Pairs trading: backtest to live paper trading

Tests whether pairs trading in US stocks and ETFs survives realistic costs, then
runs the same rules on live prices in a practice account.

**Status:** first version backtested on 2011 to 2019 and it loses money.
See the [results](docs/results_development.md).

## Run it

```
pip install -e ".[dev]"
pytest
python scripts/download_prices.py
python scripts/run_backtest.py development --random 20
```

- [Strategy rules](docs/strategy_rules.md)
- [Settings](config/strategy.toml)

Price files are saved in `data/`, which is not committed. Never commit API keys.

This is a learning project, not investment advice.
