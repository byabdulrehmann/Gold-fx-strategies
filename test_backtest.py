import numpy as np
import pandas as pd
import pytest

import backtest as bt
import candles
import sessions
import crossover
import replay
from data import excess_returns


@pytest.fixture
def returns():
    rng = np.random.default_rng(1)
    days = pd.bdate_range("2010-01-01", periods=900)
    return pd.DataFrame(rng.normal(0, 0.006, (900, 2)), index=days, columns=["XAU", "EUR"])


def positions(returns, signal=bt.trend_signal):
    return bt.run(returns, bt.target_weights(returns, signal(returns)))


@pytest.mark.parametrize("signal", [bt.trend_signal, bt.crossover_signal])
def test_future_prices_cannot_change_past_results(returns, signal):
    changed = returns.copy()
    changed.iloc[600:] = 0.05
    net, held = positions(returns, signal)
    net2, held2 = positions(changed, signal)
    assert held.iloc[599].abs().sum() > 0
    pd.testing.assert_frame_equal(net.iloc[:600], net2.iloc[:600])
    # A move on day 600 may first affect the position that earns day 602's return.
    pd.testing.assert_frame_equal(held.iloc[:602], held2.iloc[:602])


def test_random_prices_earn_nothing_before_costs():
    rng = np.random.default_rng(2)
    days = pd.bdate_range("1960-01-01", periods=15000)
    noise = pd.DataFrame(rng.normal(0, 0.006, (15000, 8)), index=days, columns=bt.COST_BPS.index)
    net, _ = bt.run(noise, bt.target_weights(noise, bt.trend_signal(noise)), cost_multiple=0)
    assert abs(bt.stats(net.sum(axis=1))["Sharpe"]) < 0.4  # about 3 standard errors over 60 years


def test_steady_trend_is_followed_in_both_directions(returns):
    trend = returns * 0.1 + [0.002, -0.002]
    _, held = positions(trend)
    assert (held["XAU"].iloc[300:] > 0).all() and (held["EUR"].iloc[300:] < 0).all()


def test_costs_match_hand_calculation(returns):
    flat = returns * 0
    targets = flat + [1.0, -2.0]
    net, held = bt.run(flat, targets)
    first = held.index[held["XAU"] != 0][0]
    financing = bt.FINANCING / bt.DAYS
    assert net.loc[first, "XAU"] == pytest.approx(-(2.0 / 1e4 + financing))
    assert net.loc[first, "EUR"] == pytest.approx(-2 * (1.0 / 1e4 + financing))
    assert net["XAU"].iloc[-1] == pytest.approx(-financing)


def test_interest_gap_uses_calendar_days_and_yesterdays_rate():
    days = pd.to_datetime(["2020-01-03", "2020-01-06"])  # Friday to Monday
    spot = pd.DataFrame({"AUD": [1.0, 1.0]}, index=days)
    rates = pd.DataFrame({"AUD": [0.05, 0.99], "USD": [0.01, 0.99]}, index=days)
    assert excess_returns(spot, rates)["AUD"].iloc[0] == pytest.approx(0.04 * 3 / 365)


def test_crossover_flips_after_the_trend_turns():
    days = pd.bdate_range("2010-01-01", periods=800)
    returns = pd.DataFrame({"XAU": np.where(np.arange(800) < 400, 0.002, -0.002)}, index=days)
    signal = bt.crossover_signal(returns)["XAU"]
    assert signal.iloc[:199].isna().all()
    assert (signal.iloc[199:401] == 1).all() and (signal.iloc[600:] == -1).all()
    assert (signal.dropna().diff().dropna() != 0).sum() == 1


def test_long_or_cash_trades_the_day_after_the_cross():
    days = pd.bdate_range("2010-01-01", periods=300)
    price = pd.Series(np.r_[np.linspace(200, 100, 150), np.linspace(101, 300, 150)], index=days)
    table = crossover.backtest(price, fast=5, slow=20)
    above = table["Fast"] > table["Slow"]
    cross = above.idxmax()
    after = days[days.get_loc(cross) + 1]
    assert table.loc[cross, "Position"] == 0 and table.loc[after, "Position"] == 1
    assert table.loc[after, "Crossover"] == pytest.approx(price.pct_change()[after] - crossover.COST)
    # Changing prices from the cross onwards cannot change anything before it.
    changed = price.copy()
    changed[cross:] *= 3
    before = table.index < cross
    pd.testing.assert_frame_equal(table[before], crossover.backtest(changed, 5, 20)[before])


def test_worked_example_matches_hand_calculation():
    table = crossover.averages_example()
    assert table["Fast"].tolist() == pytest.approx([100, 105, 112.5, 106.25, 98.125])
    assert table["Slow"].tolist() == pytest.approx([100, 102, 105.6, 104.48, 101.584])
    assert table["Signal"].tolist() == ["wait", "buy", "keep", "keep", "sell"]


def test_carry_buys_high_rates_and_sells_low_rates():
    rates = pd.DataFrame({"AUD": [0.05], "EUR": [0.02], "JPY": [0.0], "CHF": [0.0], "USD": [0.03]})
    signal = bt.carry_signal(rates).iloc[0]
    assert signal.to_dict() == {"AUD": 1.0, "EUR": 0.0, "JPY": -0.75, "CHF": -0.75}


def test_drawdown_counts_a_loss_on_the_first_day():
    assert bt.stats(pd.Series([-0.1, 0.05]))["Max drawdown"] == pytest.approx(-0.1)


def _session(prices):
    """An 8-hour New York session of 15-minute bars that open at the previous close."""
    close = np.array(prices, dtype=float)
    open_ = np.r_[close[0], close[:-1]]
    index = pd.date_range("2026-01-06 13:00", periods=32, freq="15min", tz="UTC")
    return pd.DataFrame({"Open": open_, "High": np.maximum(open_, close), "Low": np.minimum(open_, close),
                         "Close": close, "Up": True}, index=index)


def test_breakout_enters_after_signal_and_respects_stop():
    # First hour spans 100 to 102, bar 5 closes at 103, then the price falls through the stop at 100
    t = _session([100, 102, 101, 101, 101, 103, 103] + [99] * 25)
    assert sessions.day_trade(t, 4, "Breakout") == (1, 103, 100, 100, 6, 7)
    winner = _session([100, 102, 101, 101, 101, 103, 103] + [110] * 25)
    assert sessions.day_trade(winner, 4, "Breakout") == (1, 103, 100, 110, 6, 31)
    assert sessions.day_trade(_session([100, 102] + [101] * 30), 4, "Breakout") is None


def test_session_signal_ignores_later_prices():
    rng = np.random.default_rng(1)
    index = pd.date_range("2026-01-05", periods=96 * 4, freq="15min", tz="UTC")
    close = pd.Series(4000 + rng.normal(0, 3, len(index)).cumsum(), index)
    bars = pd.DataFrame({"Open": close.shift().bfill(), "Close": close})
    bars["High"], bars["Low"] = bars.max(axis=1) + 1, bars.min(axis=1) - 1
    days = pd.DatetimeIndex(["2026-01-07"])
    changed = bars.copy()
    changed.loc["2026-01-07 14:15":] *= 1.05  # 09:15 in New York, after the entry
    before, after = (sessions.all_trades(list(sessions.session_days(b, "New York", days)), "Crossover") for b in (bars, changed))
    assert (before[["Side", "Entry", "Stop distance"]] == after[["Side", "Entry", "Stop distance"]]).all(axis=None)


def test_small_account_sizing():
    trades = pd.DataFrame({"Entry": 4000.0, "Stop distance": [4.0, 15.0, 30.0], "Profit per ounce": [10.0, -15.0, 50.0]})
    result = sessions.account(trades)
    assert result["Ounces"].tolist() == [2, 1, 0]  # 1% risk, smallest lot, too risky so skipped
    assert result["Balance"].tolist() == [1020, 1005, 1005]


def test_candles_from_balance():
    balance = pd.Series([1010.0, 990.0, 1200.0], pd.to_datetime(["2026-01-05", "2026-01-20", "2026-03-10"]))
    c = candles.from_line(balance, "ME", 1000)
    assert c.loc["2026-01-31"].tolist() == [1000, 1010, 990, 990]
    assert c.loc["2026-02-28"].tolist() == [990, 990, 990, 990]  # no trades, so a flat candle
    assert c.loc["2026-03-31"].tolist() == [990, 1200, 990, 1200]


def test_replay_frame_never_shows_the_future():
    days = pd.bdate_range("2021-01-01", periods=400)
    price = pd.Series(100 + 10 * np.sin(np.arange(400) / 15), index=days)
    changed = price.where(price.index <= days[300], price * 3)

    def frame(line):
        table = crossover.backtest(line, 5, 20)
        weeks = replay.candles.from_bars(pd.DataFrame({c: line for c in ("Open", "High", "Low", "Close")}), "W-FRI")
        balance = 1000 * (1 + table[list(replay.NAMES)].fillna(0)).cumprod()
        return replay.draw_frame(table, balance, weeks, weeks.index[weeks.index <= days[300]][-1])

    assert frame(price).tobytes() == frame(changed).tobytes()
