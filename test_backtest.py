import numpy as np
import pandas as pd
import pytest

import backtest as bt
from data import excess_returns


@pytest.fixture
def returns():
    rng = np.random.default_rng(1)
    days = pd.bdate_range("2010-01-01", periods=900)
    return pd.DataFrame(rng.normal(0, 0.006, (900, 2)), index=days, columns=["XAU", "EUR"])


def positions(returns):
    return bt.run(returns, bt.target_weights(returns, bt.trend_signal(returns)))


def test_future_prices_cannot_change_past_results(returns):
    changed = returns.copy()
    changed.iloc[600:] = 0.05
    net, held = positions(returns)
    net2, held2 = positions(changed)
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


def test_carry_buys_high_rates_and_sells_low_rates():
    rates = pd.DataFrame({"AUD": [0.05], "EUR": [0.02], "JPY": [0.0], "CHF": [0.0], "USD": [0.03]})
    signal = bt.carry_signal(rates).iloc[0]
    assert signal.to_dict() == {"AUD": 1.0, "EUR": 0.0, "JPY": -0.75, "CHF": -0.75}


def test_drawdown_counts_a_loss_on_the_first_day():
    assert bt.stats(pd.Series([-0.1, 0.05]))["Max drawdown"] == pytest.approx(-0.1)
