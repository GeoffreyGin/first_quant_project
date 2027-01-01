# Strategy rules

Written before any backtest was run. The numbers are in `config/strategy.toml`.

## Question

When two closely related US stocks or ETFs drift apart, does betting that the gap
closes still make money after realistic costs?

## Candidate pairs

16 pairs, 10 of stocks and 6 of ETFs. They were picked because the businesses or
holdings are alike, not because their past prices looked good together. They were
still picked today, from companies that survived, so the results will lean
optimistic (survivorship bias). The write-up must say so.

## Choosing pairs to trade

About once a quarter, using only the previous 252 trading days:

1. Regress log price of A on log price of B. The slope is the hedge ratio and the
   residual is the spread.
2. Keep pairs whose spread passes an Engle-Granger cointegration test (p < 0.05),
   with a hedge ratio from 0.33 to 3 and a half-life from 2 to 30 days.
3. Trade the 5 with the lowest p-values.

Testing 16 pairs at 5% will let about one through by luck each time even if none
are truly linked, so a pass is a filter and not proof.

## Trading

- z-score = (spread today - average) / standard deviation, with the average,
  deviation and hedge ratio fixed from the 252-day window.
- **Enter** when |z| is above 2 and below 4: buy the cheap leg, short the expensive one.
- **Exit** when z crosses 0, when |z| reaches 4, or after 40 trading days.
- After a stop, wait for z to cross 0 before trading that pair again.
- At a quarterly refit, close any pair that is no longer selected. An open trade in
  a pair that stays selected keeps its original hedge ratio, average and deviation.
- Signals use the closing price. Trades fill at the **next day's open**.

## Size and costs

- Long plus short value is 20% of equity per pair, at most 5 pairs. The legs are
  split by the hedge ratio, so a pair is not exactly dollar-neutral.
- Whole shares only on both legs, so the backtest matches what we can short live.
- 5 basis points of slippage per leg per trade, and 0.5% a year to borrow the short
  leg. Both are assumptions and will be varied in the robustness tests.

## Safety limits

- Down 2% in a day: no new trades that day.
- Down 10% from the peak: close everything and wait for a person.

## Avoiding fooling ourselves

| Period | Dates | Use |
|---|---|---|
| Development | 2011 to 2019 | Build and tune |
| Validation | 2020 to 2022 | Compare a few final versions |
| Holdout | 2023 to 2026 | Look once, after the rules are frozen |

Report every version tried, not only the best one. Compare against holding cash and
against SPY, and report Sharpe ratio, drawdown, number of trades and results with
costs doubled.
