# Pairs trading: backtest to live paper trading

Tests whether pairs trading in US stocks and ETFs survives realistic costs, then
runs the same rules on live prices in a practice account.

**Status:** rules and data pipeline written. No backtest results yet.

## Run it

```
pip install -e ".[dev]"
pytest
python scripts/download_prices.py
```

- [Strategy rules](docs/strategy_rules.md)
- [Settings](config/strategy.toml)

Price files are saved in `data/`, which is not committed. Never commit API keys.

This is a learning project, not investment advice.
