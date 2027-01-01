# Trend-following results

The [rules and pass mark](trend_rules.md) were committed before the first run, and
nothing was changed afterwards. Starting account: $100,000. Costs are included.

**Verdict: it passed on 2007 to 2019 and 2020 to 2022, then failed the final test on
2023 to 2026.**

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
| **2023 to 2026 (final test)** | | | |
| Return per year | 4.7% | 8.4% | 18.9% |
| Sharpe ratio | 0.05 | 0.47 | 0.91 |
| Worst drop | -6.0% | -8.5% | -18.8% |

"Always invested" holds the same 8 funds and weights but ignores the trend. Sharpe
ratios are measured above the US Treasury bill rate.

## Final test

The rules were frozen at commit `7d24212` and run on 2023 to 2026 once.

- **Failed:** the Sharpe ratio had to be at least that of always invested. It was 0.05
  against 0.47.
- **Passed:** the worst drop was less than half of SPY's.

The strategy gained 19.9% in four years, barely more than US Treasury bills would have
paid. Most funds rose in this period, so stepping out of them mostly cost money. Four
years is short and the margin of error is near 1, so this does not prove the trend
signal is useless, but it gives no support for it either.

## How much to believe

- **The smaller drops are the solid finding.** They appear in all three periods and in
  every variation tried.
- **The better Sharpe ratio did not hold up.** The lead over always invested was 0.10 in
  2007 to 2019, with a margin of error near 0.6 on each ratio, and it reversed in the
  final test.
- **It makes less money than SPY.** It trailed in all three periods, partly because a
  third to a half of the account sits in cash.
- **Timing looked useful in 2007 to 2019.** With the same signals moved to the wrong dates, the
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
