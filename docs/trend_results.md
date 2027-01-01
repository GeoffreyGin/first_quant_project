# Trend-following results

The [rules and pass mark](trend_rules.md) were committed before the first run, and
nothing was changed afterwards. Starting account: $100,000. Costs are included.

## Main result

| | Trend-following | Always invested | Hold SPY |
|---|---|---|---|
| **2007 to 2019** | | | |
| Return per year | 4.7% | 5.9% | 8.9% |
| Sharpe ratio | 0.74 | 0.64 | 0.49 |
| Worst drop | -6.9% | -21.8% | -55.2% |
| **2020 to 2022** | | | |
| Return per year | 1.4% | 0.3% | 7.6% |
| Sharpe ratio | 0.14 | 0.01 | 0.39 |
| Worst drop | -8.3% | -20.0% | -33.7% |

"Always invested" holds the same 8 funds and weights but ignores the trend. Sharpe
ratios are measured above the US Treasury bill rate.

**Pass mark: met in both periods.** The Sharpe ratio was at least that of always
invested, and the worst drop was less than half of SPY's.

## How much to believe

- **The smaller drops are the solid finding.** They appear in both periods and in
  every variation tried.
- **The better Sharpe ratio is not proven.** The lead over always invested is 0.10 in
  2007 to 2019, with a margin of error near 0.6 on each ratio.
- **It makes less money than SPY.** It trailed in both periods, mostly because a large
  part of the account sits in cash (35% in the first period, 52% in the second).
- **Timing seems to matter.** With the same signals moved to the wrong dates, the
  Sharpe ratio averaged 0.24, and the real timing beat 96 of 100 such runs.
- **2008 helps a lot.** The funds were chosen today, and it was already known that
  trend-following did well that year.

## Variations, 2007 to 2019

| Run | Return per year | Sharpe | Worst drop |
|---|---|---|---|
| Baseline | 4.7% | 0.74 | -6.9% |
| No costs | 4.9% | 0.78 | -6.7% |
| Double costs | 4.5% | 0.70 | -7.1% |
| 4x costs | 4.1% | 0.63 | -7.5% |
| 3 months only | 5.1% | 0.75 | -7.4% |
| 6 months only | 4.6% | 0.67 | -8.5% |
| 12 months only | 4.4% | 0.63 | -8.5% |
| Monthly decisions | 5.0% | 0.77 | -6.4% |
| 20-day volatility | 4.4% | 0.68 | -7.2% |
| 120-day volatility | 4.6% | 0.72 | -7.1% |

Two did slightly better than the baseline. The rules were not switched to them,
because the differences are well within luck.

2023 to 2026 has not been run. It is kept for one final test.
