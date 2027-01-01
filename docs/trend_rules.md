# Trend-following rules

Written and committed before this strategy was run on any data. The numbers are in
`config/trend.toml`. It replaces [pairs trading](strategy_rules.md), which
[lost money in testing](results_development.md).

## Question

Does holding funds only while they are rising beat holding the same funds all the
time, after costs?

## Rules

- **Funds:** 8 large ETFs covering US, developed and emerging stocks, real estate,
  medium and long US government bonds, gold and commodities. No short selling and
  no borrowing.
- **Signal:** for each fund, check whether its return including dividends was
  positive over the last 3, 6 and 12 months. The score is the share of the three
  that were positive: 0, 1/3, 2/3 or 1. Using three spans avoids betting on one
  lucky number.
- **Size:** calmer funds get more money. Base weights are proportional to 1 divided
  by 60-day volatility across all 8 funds, and no fund gets more than 25%. Each
  base weight is multiplied by the fund's score, and the rest stays in cash.
- **Timing:** decide at the close of the last trading day each week, and trade at
  the next day's open. Skip changes smaller than 1% of the account unless the
  target is zero.
- **Costs:** 5 basis points of slippage per trade. Cash earns nothing, which is
  slightly harsh.
- **Safety:** down 20% from the peak, sell everything and wait for a person.

## Pass mark

On 2007 to 2019, after costs, **both** must hold:

1. Sharpe ratio at least as high as the same funds and weights with the trend signal
   switched off ("always invested").
2. Worst drop less than half of SPY's.

If it passes, the same rules run on 2020 to 2022. Nothing is re-tuned in between.
2023 to 2026 is looked at once, after the rules are frozen.

Beating SPY's total return is not the goal. In long rising markets this strategy
should be expected to trail it.

## Known biases

The 8 funds were picked today, and trend-following is already known to have done well
in 2008. Both make the 2007 to 2019 results lean optimistic.
