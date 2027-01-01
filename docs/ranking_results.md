# Machine learning stock ranking: results

The [rules and pass mark](ranking_rules.md) were committed before the first run and not
changed. Costs are included. Starting account: $100,000.

**Verdict: promising, not proven.** It passed all three marks on 2011 to 2019, one of
them narrowly. On 2020 to 2026 it passed two and just missed the third, so by our own
rules it did not pass.

## Main result

| | Machine learning | All 100 stocks | 12-month return | Hold SPY |
|---|---|---|---|---|
| **2011 to 2019** | | | | |
| Return per year | 16.4% | 13.4% | 15.4% | 13.2% |
| Sharpe ratio | 0.93 | 0.85 | 0.82 | |
| Worst drop | -23.9% | -21.3% | -27.8% | -19.3% |
| Information ratio (needs 0.5) | 0.53 | | 0.28 | |
| **2020 to 2026** | | | | |
| Return per year | 19.3% | 14.3% | 15.0% | 13.7% |
| Sharpe ratio | 0.67 | 0.60 | 0.51 | |
| Worst drop | -35.8% | -34.3% | -48.6% | -33.7% |
| Information ratio (needs 0.5) | **0.48** | | 0.18 | |

"All 100 stocks" holds the same 100 companies equally. "12-month return" uses the same
trading rules but ranks by past return only.

## How much to believe

- **The ranking carries some information.** Higher scores went with slightly higher
  returns the next week in both periods (average rank correlation 0.023 and 0.018,
  t-statistics 3.6 and 1.9). In 2011 to 2019, the 20 worst-ranked stocks did worse
  than average.
- **Part of the lead is extra market risk.** The chosen stocks move about 1.14 times as
  much as the average. Allowing for that, the lead over all 16 years shrinks from 4.2%
  to about 2.4% a year, with a t-statistic of 1.1. That could be luck. This check was
  added after seeing the results.
- **Costs matter.** It trades about 40 times the account's value a year. Doubling the
  cost assumption on 2011 to 2019 cut the information ratio from 0.53 to 0.18.
- **The trees barely beat a linear model** (Sharpe 0.93 and 0.93 on 2011 to 2019), so
  the gain comes from the inputs more than from the fancier model.
- **Missing companies flatter all stock results here.** Prices were available for 68% of
  index members in 2011, rising to 98% in 2026. Most of the missing ones were bought
  or went bust. This makes the comparison with SPY unfair, and the comparison with the
  same 100 stocks fairer.
- **It can still fall hard:** -35.8% in the 2020 crash.

## Variations, 2011 to 2019

| Run | Return per year | Sharpe | Information ratio |
|---|---|---|---|
| Main version | 16.4% | 0.93 | 0.53 |
| Linear model | 15.9% | 0.93 | 0.36 |
| No costs | 18.7% | 1.04 | 0.89 |
| Double costs | 14.1% | 0.81 | 0.18 |
| Hold 10 | 21.3% | 1.06 | 0.84 |
| Hold 30 | 16.2% | 0.95 | 0.62 |
| No keep rule | 17.5% | 0.97 | 0.67 |
| Worst 20 instead | 9.2% | 0.56 | -0.52 |

Some variations did better. The rules were not switched to them, because picking the
best after the fact is how backtests fool people.

All data has now been used. The next fair test is live trading on simulated money.
