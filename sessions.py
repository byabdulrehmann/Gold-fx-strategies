"""Day trading gold with $1,000 in the Asian and New York sessions: python sessions.py.

Rules, fixed before the first run. One trade a day per session, always closed by the end of the session:
  Breakout   after the first hour, follow the first 15-minute close outside that hour's range.
             The stop goes on the other side of the range.
  Crossover  after the first hour, buy if the 50-bar EWMA is above the 200-bar one, otherwise sell short.
             The stop is one first-hour range away.
  Always buy the same as Crossover but always long. A rule has to beat this to be worth anything.
"""
import os
import sys
import webbrowser

import matplotlib.pyplot as plt
import numpy as np
import pandas as pd
from matplotlib.dates import DateFormatter

import backtest as bt
import candles
from crossover import PLUM, START_BALANCE, paint
from data import cached, cached_bars, futures_1h, spot_15m, yahoo_gold
from study import MUTED, OUT, panel

RISK = 0.01  # aim to lose 1% of the balance when the stop is hit
MAX_RISK = 0.02  # take the smallest lot only if it risks no more than this
LEVERAGE = 20  # EU and UK retail limit on gold
COST = bt.COST_BPS["XAU"] / 1e4  # spread and slippage, paid on entry and on exit
SESSIONS = {"Asian": ("Asia/Tokyo", 8, 16), "New York": ("America/New_York", 8, 16)}  # local hours
RULES = ("Breakout", "Crossover", "Always buy")
FROM = "2021-01-01"


def session_days(bars, session, open_days):
    """Yield (date, bars) for each complete session. The averages only use bars that have closed."""
    zone, start, end = SESSIONS[session]
    per_hour = round(pd.Timedelta("1h") / bars.index.to_series().diff().median())
    fast, slow = (n * per_hour / 4 for n in bt.CROSSOVER)  # same length in hours on any bar size
    local = bars.assign(Up=bars["Close"].ewm(span=fast).mean() > bars["Close"].ewm(span=slow).mean())
    local.index = local.index.tz_convert(zone)
    local = local[(local.index.hour >= start) & (local.index.hour < end)]
    for day, t in local.groupby(local.index.tz_localize(None).normalize()):
        if day in open_days and len(t) == (end - start) * per_hour:
            yield day, t, per_hour


def day_trade(t, per_hour, rule):
    """Return (side, entry, stop, exit, entry bar, exit bar) for one session, or None when there is no signal."""
    o, h, l, c = (t[x].to_numpy() for x in ("Open", "High", "Low", "Close"))
    high, low = h[:per_hour].max(), l[:per_hour].min()
    if rule == "Breakout":
        outside = np.flatnonzero((c[per_hour:-1] > high) | (c[per_hour:-1] < low))
        if not len(outside):
            return None
        signal = per_hour + outside[0]
        side = 1 if c[signal] > high else -1
    else:
        signal = per_hour - 1
        side = 1 if rule == "Always buy" or t["Up"].iloc[signal] else -1
    first = signal + 1  # trade at the next bar's open, after the signal bar has closed
    entry = o[first]
    stop = (low if side == 1 else high) if rule == "Breakout" else entry - side * (high - low)
    if side * (entry - stop) <= 0:
        return None
    for i in range(first, len(c)):
        if (l[i] <= stop) if side == 1 else (h[i] >= stop):
            return side, entry, stop, min(o[i], stop) if side == 1 else max(o[i], stop), first, i  # a gap fills worse
    return side, entry, stop, c[-1], first, len(c) - 1


def all_trades(days, rule, cost=COST):
    """One row per trade. `days` is the list that session_days yields."""
    rows = []
    for day, t, per_hour in days:
        trade = day_trade(t, per_hour, rule)
        if trade:
            side, entry, stop, exit_ = trade[:4]
            rows.append((day, side, entry, abs(entry - stop), side * (exit_ - entry) - cost * (entry + exit_)))
    df = pd.DataFrame(rows, columns=["Day", "Side", "Entry", "Stop distance", "Profit per ounce"]).set_index("Day")
    # What the trade does to an account of any size that risks 1%
    df["Return"] = np.minimum(RISK / df["Stop distance"], LEVERAGE / df["Entry"]) * df["Profit per ounce"]
    return df


def account(trades, balance=START_BALANCE):
    """Real lot sizes: gold trades in steps of 0.01 lot, which is one ounce. Zero ounces means skipped."""
    ounces, balances = [], []
    for entry, distance, profit in trades[["Entry", "Stop distance", "Profit per ounce"]].itertuples(index=False):
        size = np.floor(min(RISK * balance / distance, LEVERAGE * balance / entry))
        if size < 1:
            size = float(distance <= MAX_RISK * balance and entry <= LEVERAGE * balance)
        balance += size * profit
        ounces.append(size)
        balances.append(balance)
    return trades.assign(Ounces=ounces, Balance=balances)


def longest_losing_run(profit):
    lost = profit < 0
    return int(lost.groupby((~lost).cumsum()).sum().max())


def summary(trades):
    a = account(trades)
    r = trades["Return"]
    path = pd.concat([pd.Series([START_BALANCE]), a["Balance"]])
    return {
        "Signals": len(r), "Win rate": (r > 0).mean(), "Average % per trade": r.mean() * 100,
        "t-stat": r.mean() / r.std() * len(r) ** 0.5, "Any-size balance": START_BALANCE * (1 + r).prod(),
        "$1,000 became": a["Balance"].iloc[-1], "Taken": (a["Ounces"] > 0).mean(),
        "Worst fall": (path / path.cummax() - 1).min(), "Longest losing run": longest_losing_run(r),
    }


def preparation(split, year=2026):
    """What a session looked like in the latest year, in dollars per ounce."""
    rows = {}
    for session, sessions in split.items():
        days = [(t["High"][:k].max() - t["Low"][:k].min(), t["High"].max() - t["Low"].min(), t["Close"].iloc[-1], t["Spread"].median())
                for d, t, k in sessions if d.year == year]
        first, whole, close, spread = np.median(days, axis=0)
        rows[session] = {"First-hour range": first, "Whole-session range": whole, "Measured spread": spread,
                         "Cost of a 0.01 lot trade": 2 * COST * close,
                         "Balance needed": first / RISK}
    return pd.DataFrame(rows).T


def plot(accounts, table):
    fig, axes = plt.subplots(2, 3, figsize=(14, 8), sharex=True, sharey=True, layout="constrained")
    fig.suptitle("What $1,000 became day trading gold, after costs. One candle a month", x=0.01, ha="left",
                 fontsize=17, fontweight="bold", color=PLUM)
    for ax, (session, rule) in zip(axes.flat, accounts):
        panel(ax, f"{session}, {rule.lower()}: ${table.loc[(session, rule), '$1,000 became']:,.0f}")
        ax.axhline(START_BALANCE, color=MUTED, lw=1, ls=":")
        candles.draw(ax, candles.from_line(accounts[session, rule]["Balance"], "ME", START_BALANCE))
        ax.yaxis.set_major_formatter("${x:,.0f}")
    path = OUT / "sessions.png"
    fig.savefig(path, dpi=170)
    plt.close(fig)
    return path


def plot_trades(split):
    """The latest breakout trade in each session, so the examples are not picked for looks."""
    fig, axes = plt.subplots(2, 1, figsize=(12, 9), layout="constrained")
    fig.suptitle("The latest breakout trade in each session. One candle is 15 minutes", x=0.01, ha="left",
                 fontsize=17, fontweight="bold", color=PLUM)
    for ax, (session, days) in zip(axes, split.items()):
        day, t, per_hour, trade = next((d, t, k, trade) for d, t, k in reversed(days)
                                       if (trade := day_trade(t, k, "Breakout")))
        side, entry, stop, exit_, first, last = trade
        x = t.index.tz_localize(None)
        bar = x[1] - x[0]
        profit = side * (exit_ - entry) - COST * (entry + exit_)
        panel(ax, f"{session}, {day:%d %B %Y}: {'bought' if side == 1 else 'sold short'} at ${entry:,.2f}, closed at "
                  f"${exit_:,.2f}, {'made' if profit > 0 else 'lost'} ${abs(profit):,.2f} an ounce after costs")
        ax.axvspan(x[0] - bar / 2, x[per_hour] - bar / 2, color="#fdf6dc", lw=0, label="First hour")
        candles.draw(ax, t, x)
        ax.hlines(stop, x[first], x[last], color=candles.DOWN, ls="--", lw=1.5, label="Stop")
        ax.plot([x[first] - bar / 2, x[last] + bar / 2], [entry, exit_], color=PLUM, lw=1.5, marker="o", ms=7, zorder=5,
                label="Entry to exit")
        ax.legend(loc="center left", bbox_to_anchor=(1, 0.5), frameon=False, labelcolor=PLUM)
        ax.xaxis.set_major_formatter(DateFormatter("%H:%M"))
        ax.yaxis.set_major_formatter("${x:,.0f}")
        ax.set_xlabel(f"Time in {'Tokyo' if session == 'Asian' else session}", color=MUTED)
    path = OUT / "sessions_trades.png"
    fig.savefig(path, dpi=170)
    plt.close(fig)
    return path


def print_report(table, prep, hold):
    def heading(text):
        print("\n" + paint(text, "gold") + "\n" + paint("-" * 76, "dim"))

    print("\n" + paint("DAY TRADING GOLD WITH $1,000", "bold"))
    print(paint("January 2021 to 24 December 2026, one trade a day in each session", "dim"))
    heading("1. What $1,000 became, after costs")
    print(paint(f"{'':22}{'Balance':>9}{'Wins':>7}{'Worst fall':>12}{'Trades taken':>14}{'Losing run':>12}", "dim"))
    for (session, rule), r in table.iterrows():
        money = f"${r['$1,000 became']:,.0f}"
        print(f"{session:10}{rule:12}{paint(f'{money:>9}', 'good' if r['$1,000 became'] > START_BALANCE else 'bad')}"
              f"{r['Win rate']:>7.0%}{r['Worst fall']:>12.0%}{r['Taken']:>14.0%}{r['Longest losing run']:>12.0f}")
    print(f"{'Buy gold and wait':22}{paint(f'${hold:,.0f}'.rjust(9), 'good')}")
    heading("2. Going into 2027: a normal session in 2026")
    print(paint(f"{'':34}{'Asian':>12}{'New York':>12}", "dim"))
    for column, label in (("First-hour range", "First-hour range, per ounce"),
                          ("Whole-session range", "Whole-session range, per ounce"),
                          ("Measured spread", "Measured spread, per ounce"),
                          ("Cost of a 0.01 lot trade", "Cost charged per 0.01 lot trade"),
                          ("Balance needed", "Balance to risk 1% on 0.01 lot")):
        digits = 0 if column == "Balance needed" else 2
        print(f"{label:34}" + "".join(f"{f'${prep.loc[s, column]:,.{digits}f}':>12}" for s in SESSIONS))


def main():
    os.system("")  # turns on colours in older Windows terminals
    sys.stdout.reconfigure(encoding="utf-8")
    daily = cached("XAU_2026", lambda: yahoo_gold("2026-12-31"))
    bars = cached_bars("XAU_15m", spot_15m)
    days = daily[FROM:].index  # skips exchange holidays
    split = {s: list(session_days(bars, s, days)) for s in SESSIONS}
    trades = {(s, r): all_trades(split[s], r) for s in SESSIONS for r in RULES}
    table = pd.DataFrame({k: summary(t) for k, t in trades.items()}).T
    years = pd.DataFrame({k: t["Return"].groupby(t.index.year).sum() * 100 for k, t in trades.items()}).T
    costs = pd.DataFrame({(s, r): {f"{c * 1e4:g} bps": all_trades(split[s], r, c)["Return"].mean() * 100
                                  for c in (0, COST / 2, COST, COST * 2)} for s, r in trades}).T
    prep = preparation(split)

    # The same rules on hourly bars of spot gold and of gold futures, over the days both have
    futures = cached_bars("GC_1h", futures_1h)
    hourly = bars.resample("1h").agg({"Open": "first", "High": "max", "Low": "min", "Close": "last"}).dropna()
    both = futures.index.intersection(hourly.index)
    sources = {(name, s): list(session_days(b.loc[both], s, days))
               for name, b in (("Spot", hourly), ("Futures", futures)) for s in SESSIONS}
    check = pd.DataFrame({(s, r): {name: all_trades(sources[name, s], r)["Return"].mean() * 100
                                   for name in ("Spot", "Futures")} for s, r in trades}).T

    OUT.mkdir(exist_ok=True)
    for name, t in {"result": table, "years": years, "costs": costs, "2027": prep, "futures_check": check}.items():
        t.astype(float).round(4).to_csv(OUT / f"sessions_{name}.csv")
    print_report(table, prep, START_BALANCE * daily[FROM:].iloc[-1] / daily[:FROM].iloc[-1])
    for chart in (plot({k: account(t) for k, t in trades.items()}, table), plot_trades(split)):
        print(paint(f"\nChart: {chart}", "dim"))
        if sys.stdout.isatty():
            webbrowser.open(chart.as_uri())


if __name__ == "__main__":
    main()
