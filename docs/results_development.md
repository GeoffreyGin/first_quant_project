# Backtest results, 2011 to 2019

**The first version loses money.** It returned -4.8% in total over nine years
(Sharpe -0.69, give or take about 0.73), with 49 trades and a 27% win rate. It loses
3.7% even with no trading costs, so costs are not the cause. The margin of error
includes zero, so this shows no evidence of an edge rather than proof of a
reliable loss. Cash is assumed to earn nothing.

| Run | Total return | Sharpe | Trades |
|---|---|---|---|
| Baseline | -4.8% | -0.69 | 49 |
| No costs | -3.7% | -0.52 | 49 |
| Double costs | -6.0% | -0.86 | 49 |
| Enter at 1.5 | -6.9% | -0.87 | 66 |
| Enter at 2.5 | -3.5% | -0.56 | 39 |
| Exit at 0.5 | -4.2% | -0.63 | 51 |
| Stop at 3 | -3.8% | -0.75 | 41 |
| No stop | -4.4% | -0.47 | 62 |
| Half-year window | +1.5% | 0.18 | 64 |
| Monthly refit | -3.3% | -0.45 | 56 |
| No p-value filter | -0.6% | -0.03 | 142 |
| 20 sets of random pairs, average | -1.2% | -0.16 | 18 |
| Hold SPY | +206.6% | 0.94 | |

## What went wrong

- **Gaps kept widening.** 20 of 49 trades hit the stop and lost $6,563 on a $100,000
  account. Only 6 closed as intended, earning $2,005.
- **The past link did not last.** A pair that passed the test on one year of prices
  often drifted apart in the next quarter. The chosen pairs did no better than
  random ones, so the selection step added nothing.
- **Too few trades.** Usually 1 or 2 pairs passed each quarter, and on average only
  10% of the account was invested.

The half-year window made a small profit, but it is the best of ten variations and
well within luck. Picking it for that reason would be overfitting.

The 2020 to 2022 and 2023 to 2026 periods have not been run. They are being kept for
a version that earns it.

Every run is in `results/development/runs.csv`.
