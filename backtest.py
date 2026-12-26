"""Trend, carry and EWMA crossover rules, and the backtest. Every parameter was fixed before the first performance run."""
import numpy as np
import pandas as pd

LOOKBACKS = (21, 63, 252)  # 1, 3 and 12 months, equally weighted
CROSSOVER = (50, 200)  # fast and slow EWMA spans in days
VOL_TARGET = 0.40  # annual volatility per position, before dividing by the number of assets
VOL_COM = 60  # centre of mass, in days, of the volatility estimate
LAG = 2  # signal at close t, trade at close t+1, first return earned on t+2
DAYS = 252

# Assumed one-way trading cost in basis points (half the spread plus slippage)
COST_BPS = pd.Series({"XAU": 2.0, "EUR": 1.0, "GBP": 1.5, "AUD": 1.5, "NZD": 2.5, "JPY": 1.0, "CAD": 1.5, "CHF": 1.5})
FINANCING = 0.005  # assumed broker markup per year on the size of every open position


def trend_signal(returns, lookbacks=LOOKBACKS):
    """Average direction of past excess returns, from -1 (all down) to +1 (all up)."""
    return sum(np.sign(returns.rolling(n).sum()) for n in lookbacks) / len(lookbacks)


def crossover_averages(returns, fast, slow):
    """Fast and slow EWMA of an index built from excess returns, so interest is included."""
    index = (1 + returns).cumprod()
    return index.ewm(span=fast, min_periods=slow).mean(), index.ewm(span=slow, min_periods=slow).mean()


def crossover_signal(returns, fast=CROSSOVER[0], slow=CROSSOVER[1]):
    """+1 while the fast average is above the slow one, -1 while it is below."""
    fast_line, slow_line = crossover_averages(returns, fast, slow)
    return np.sign(fast_line - slow_line)


def carry_signal(rates):
    """Rank currencies by interest rate, from -1 (lowest) to +1 (highest). The dollar is ranked too."""
    rank = rates.rank(axis=1)  # ties share the average rank
    return (2 * (rank - 1) / (rates.shape[1] - 1) - 1).drop(columns="USD")


def target_weights(returns, signal):
    """Size each position to equal risk. Returns weights as a fraction of equity."""
    vol = returns.ewm(com=VOL_COM, min_periods=DAYS).std() * np.sqrt(DAYS)
    return signal * VOL_TARGET / vol / returns.shape[1]


def run(returns, targets, cost_multiple=1.0):
    """Net daily returns per asset, rebalanced on the last trading day of each week.

    shortcut: weights are held constant between rebalances, ignoring drift within the week;
    track positions in units if moving to monthly rebalancing or live trading.
    """
    week = targets.index.to_period("W")
    last_day = np.append(week[1:] != week[:-1], False)  # the final week may be incomplete
    held = targets.where(pd.Series(last_day, targets.index), axis=0).ffill().shift(LAG).fillna(0.0)
    trades = held.diff().abs().fillna(held.abs())
    costs = trades * COST_BPS[returns.columns] / 1e4 + held.abs() * FINANCING / DAYS
    net = held * returns - cost_multiple * costs
    return net, held


def stats(daily):
    equity = (1 + daily).cumprod()
    drawdown = equity / equity.cummax().clip(lower=1) - 1
    return {
        "Return": daily.mean() * DAYS,
        "Vol": daily.std() * np.sqrt(DAYS),
        "Sharpe": daily.mean() / daily.std() * np.sqrt(DAYS),
        "Max drawdown": drawdown.min(),
    }


def sharpe_interval(daily, block=21, samples=2000, seed=0):
    """95% interval for the Sharpe ratio, resampling month-long blocks to keep autocorrelation."""
    x, rng = daily.to_numpy(), np.random.default_rng(seed)
    starts = rng.integers(0, len(x), (samples, len(x) // block + 1))
    picks = (starts[:, :, None] + np.arange(block)).reshape(samples, -1)[:, : len(x)] % len(x)
    draws = x[picks]
    return np.percentile(draws.mean(1) / draws.std(1) * np.sqrt(DAYS), [2.5, 97.5])
