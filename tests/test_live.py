import numpy as np
import pandas as pd
import pytest

from trend.live import Refused, execute, last_session, make_plan
from trend.strategy import load_config, target_shares, target_weights

CFG = load_config()
FUNDS = list(CFG["funds"])
DAYS = pd.bdate_range("2025-01-01", "2026-06-30")
FRIDAY_NIGHT = pd.Timestamp("2026-06-13 01:37", tz="UTC")
TUESDAY_NIGHT = pd.Timestamp("2026-06-10 01:37", tz="UTC")


class Fake:
    """Stands in for Alpaca: weekdays are trading days, prices are random."""

    def __init__(self, positions=None, equity=100_000, missing_last=False):
        rng = np.random.default_rng(0)
        self.raw = pd.DataFrame(100 * np.exp(np.cumsum(rng.normal(0.0005, 0.01, (len(DAYS), 8)), 0)), DAYS, FUNDS)
        self.adj = self.raw * np.linspace(0.97, 1, len(DAYS))[:, None]
        self.held, self.equity, self.missing_last = positions or {}, equity, missing_last
        self.sent, self.stray = {}, []

    def calendar(self, start, end):
        return [(d, (d + pd.Timedelta(hours=16)).tz_localize("America/New_York")) for d in DAYS[(DAYS >= start) & (DAYS <= end)]]

    def account(self):
        return {"equity": str(self.equity)}

    def positions(self):
        return self.held

    def open_orders(self):
        return [{"client_order_id": i} for i in [*self.sent, *self.stray]]

    def order_exists(self, client_id):
        return client_id in self.sent

    def submit(self, symbol, qty, side, client_id):
        self.sent[client_id] = (symbol, qty, side)

    def daily_closes(self, symbols, start, end, adjustment):
        last = pd.Timestamp(end).tz_convert("America/New_York").tz_localize(None).normalize()
        df = (self.raw if adjustment == "raw" else self.adj).loc[start:last, symbols]
        return df.iloc[:-1] if self.missing_last else df


def test_friday_orders_match_the_backtest_rule():
    api = Fake()
    plan = make_plan(api, CFG, FRIDAY_NIGHT)
    day = pd.Timestamp("2026-06-12")
    w = target_weights(api.adj.loc[:day].to_numpy(), CFG)
    want = target_shares(w, 100_000, api.raw.loc[day].to_numpy(), np.zeros(8), 0.01)
    assert plan.day == day
    assert {s: q for s, q, side, _ in plan.orders} == {s: int(q) for s, q in zip(FUNDS, want) if q}
    assert all(side == "buy" for _, _, side, _ in plan.orders)


def test_midweek_does_nothing_unless_forced():
    assert make_plan(Fake(), CFG, TUESDAY_NIGHT).orders == []
    assert make_plan(Fake(), CFG, TUESDAY_NIGHT, force=True).orders


def test_monday_backup_uses_friday_and_does_not_repeat_orders():
    api = Fake()
    assert execute(api, make_plan(api, CFG, FRIDAY_NIGHT)) > 0
    monday = make_plan(api, CFG, pd.Timestamp("2026-06-15 12:17", tz="UTC"))
    assert monday.day == pd.Timestamp("2026-06-12")
    assert execute(api, monday) == 0


def test_holiday_shortened_week():
    close = lambda d: pd.Timestamp(f"{d} 16:00", tz="America/New_York")
    s = [(pd.Timestamp(d), close(d)) for d in ("2027-03-24", "2027-03-25", "2027-03-29")]   # Good Friday off
    assert last_session(s, pd.Timestamp("2027-03-26 01:37", tz="UTC")) == (pd.Timestamp("2027-03-25"), True)


def test_running_during_the_session_ignores_the_unfinished_day():
    plan = make_plan(Fake(), CFG, pd.Timestamp("2026-06-12 15:00", tz="UTC"))
    assert plan.day == pd.Timestamp("2026-06-11") and plan.orders == []


@pytest.mark.parametrize("api", [
    Fake(missing_last=True), Fake(positions={"TSLA": 5.0}), Fake(positions={"SPY": -5.0})])
def test_refuses_when_something_looks_wrong(api):
    with pytest.raises(Refused):
        make_plan(api, CFG, FRIDAY_NIGHT)


def test_refuses_when_unknown_orders_are_open():
    api = Fake()
    plan = make_plan(api, CFG, FRIDAY_NIGHT)
    api.stray = ["manual-order"]
    with pytest.raises(Refused):
        execute(api, plan)
    assert not api.sent


def test_drawdown_halt_sells_everything_and_stays_halted():
    api = Fake(positions={"SPY": 10.0, "GLD": 3.0}, equity=79_000)
    for plan in (make_plan(api, CFG, TUESDAY_NIGHT, [100_000]),
                 make_plan(api, CFG, TUESDAY_NIGHT, [], halted=True)):
        assert plan.halt
        assert {(s, q, side) for s, q, side, _ in plan.orders} == {("SPY", 10, "sell"), ("GLD", 3, "sell")}
