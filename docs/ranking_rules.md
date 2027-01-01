# Machine learning stock ranking: rules

Written and committed before this strategy was run on any data. The numbers are in
`config/ranking.toml`. It follows [pairs trading](strategy_rules.md) and
[trend-following](trend_rules.md), which both failed their tests.

## Question

Can a model that learns from past price and volume patterns pick large US stocks that
beat the average large US stock, after costs?

## Stocks

- On each decision day, the 100 most-traded companies that were **in the S&P 500 on
  that day**. Using today's list instead would quietly pick companies because they
  went on to do well.
- Membership history comes from [fja05680/sp500](https://github.com/fja05680/sp500)
  (MIT licence). Prices come from Yahoo Finance.
- Yahoo has no prices for many companies that were later bought or went bust. That
  bias remains. The share of members with prices is reported by year, and the main
  comparison uses the same stocks, so it carries the same bias.

## What the model sees

Thirteen numbers per stock: returns over 1 week, 1, 3 and 6 months, and 12 months
skipping the last; volatility over 1 and 3 months; distance from the 12-month high;
recent against normal volume; the biggest one-day gain in the last month; the
overnight and the daytime part of last month's return; and sensitivity to the market.
Each is turned into a rank among that day's stocks, so the model compares stocks with
each other and does not guess where the market is going.

## What it learns

The rank of each stock's return from the next open to the open one week later. The
model is gradient-boosted decision trees with cautious settings that are not tuned.
It learns from all S&P 500 members with prices, and trades only the 100.

It is retrained at the start of each year on everything up to then. An example is used
only if its outcome was already known on the training day.

## Trading

- Decide at the close of the last trading day each week, trade at the next open.
- Hold the 20 top-ranked stocks in equal amounts. A held stock stays until it falls
  below rank 40, which avoids needless trading.
- No short selling and no borrowing. 5 basis points of slippage per trade.

## Pass mark

On 2011 to 2019, after costs, **all three** must hold:

1. Sharpe ratio above holding all 100 stocks equally.
2. Sharpe ratio above a simple version that ranks by 12-month return, so the machine
   learning has to earn its place.
3. Information ratio of at least 0.5. This is the yearly return above the 100-stock
   average, divided by how much that gap varies.

If it passes, the same rules run once on 2020 to 2026. Nothing is re-tuned in between.
We already know how markets behaved in those years from earlier tests, so that run is
a check and not a clean final test. Live trading on simulated money is the final test.
