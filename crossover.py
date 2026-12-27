"""EWMA crossover against buy and hold on daily gold prices: python crossover.py."""
import os
import sys
import webbrowser

import matplotlib.pyplot as plt
import pandas as pd

import backtest as bt
import candles
from data import cached, cached_bars, yahoo_bars, yahoo_gold
from study import MUTED, OUT, panel

GOLD, PLUM = "#e0a800", "#2d0f33"
START_BALANCE = 1000.0
FROM, TO = "2021-01-01", "2026-12-31"
COST = bt.COST_BPS["XAU"] / 1e4  # paid on every buy and every sell


def backtest(price, fast=bt.CROSSOVER[0], slow=bt.CROSSOVER[1]):
    """Own the asset while the fast EWMA is above the slow one, otherwise hold cash."""
    table = pd.DataFrame({
        "Price": price,
        "Fast": price.ewm(span=fast, min_periods=slow).mean(),
        "Slow": price.ewm(span=slow, min_periods=slow).mean(),
    })
    # Shifted one day: today's position uses only yesterday's close
    table["Position"] = (table["Fast"] > table["Slow"]).astype(int).shift(1, fill_value=0)
    table["Buy and hold"] = price.pct_change()
    trades = table["Position"].diff().abs().fillna(0)
    table["Crossover"] = table["Position"] * table["Buy and hold"] - trades * COST
    return table


def summary(daily):
    growth = (1 + daily).prod()
    years = len(daily) / bt.DAYS
    s = bt.stats(daily)
    low, high = bt.sharpe_interval(daily)
    return {"Total return": growth - 1, "Return a year": growth ** (1 / years) - 1, "Volatility": s["Vol"],
            "Sharpe": s["Sharpe"], "Sharpe low": low, "Sharpe high": high, "Max drawdown": s["Max drawdown"]}


def trade_list(table):
    """One row per holding period inside the window. The last one may still be open."""
    held = table[table["Position"] == 1]
    run = (table["Position"].diff() != 0).cumsum()[held.index]
    return held.groupby(run).apply(lambda t: pd.Series({
        "First day held": t.index[0].date(), "Last day held": t.index[-1].date(), "Days": len(t),
        "Return": (1 + t["Crossover"]).prod() - 1,
        "Status": "open" if t.index[-1] == table.index[-1] else "closed",
    })).reset_index(drop=True)


def averages_example():
    """Five made-up prices with short averages, to show how the signal works."""
    table = pd.DataFrame({"Price": [100.0, 110, 120, 100, 90]}, index=["Start", "Day 1", "Day 2", "Day 3", "Day 4"])
    table["Fast"] = table["Price"].ewm(span=3, adjust=False).mean()  # moves 1/2 of the way each day
    table["Slow"] = table["Price"].ewm(span=9, adjust=False).mean()  # moves 1/5 of the way each day
    above = table["Fast"] > table["Slow"]
    table["Signal"] = ["wait"] + ["buy" if a and not b else "sell" if b and not a else "keep" if a else "wait"
                                  for b, a in zip(above, above[1:])]
    return table


def paint(text, color):
    if not sys.stdout.isatty() or "NO_COLOR" in os.environ:
        return text
    return f"\033[{ {'gold': '38;5;220', 'good': '38;5;78', 'bad': '38;5;203', 'dim': '38;5;245', 'bold': '1'}[color] }m{text}\033[0m"


def print_report(table, result, trades, rank, pairs):
    def heading(text):
        print("\n" + paint(text, "gold") + "\n" + paint("-" * 58, "dim"))

    print("\n" + paint("EWMA CROSSOVER ON GOLD", "bold"))
    print(paint(f"{table.index[0]:%d %b %Y} to {table.index[-1]:%d %b %Y}, {len(table):,} trading days", "dim"))

    heading("1. How the averages work (small made-up example)")
    print(paint(f"{'':8}{'Price':>8}{'Fast':>9}{'Slow':>9}   Signal", "dim"))
    for day, row in averages_example().iterrows():
        color = {"buy": "good", "sell": "bad"}.get(row["Signal"], "dim")
        print(f"{day:8}{row['Price']:>8.0f}{row['Fast']:>9.1f}{row['Slow']:>9.1f}   {paint(row['Signal'].upper(), color)}")
    print("Fast rises above slow: buy. Fast drops below slow: sell.")

    heading("2. Every real trade (50-day and 200-day averages)")
    print(paint(f"{'Held from':14}{'Held to':14}{'Days':>5}{'Result':>9}", "dim"))
    for _, t in trades.iterrows():
        change = f"{t['Return']:+.0%}"
        still_open = "  still open" if t["Status"] == "open" else ""
        print(f"{t['First day held']:%d %b %Y}   {t['Last day held']:%d %b %Y}   {t['Days']:>5}"
              f"{paint(f'{change:>9}', 'good' if t['Return'] > 0 else 'bad')}{still_open}")

    heading("3. What $1,000 became")
    dollars = START_BALANCE * (1 + result["Total return"])
    for name, value in dollars.items():
        bar = "\u2588" * round(30 * value / dollars.max())
        print(f"{name:14}{paint(bar, 'gold' if name == 'Buy and hold' else 'dim')} ${value:,.0f}")

    heading("4. Side by side")
    print(paint(f"{'':18}{'Crossover':>12}{'Buy and hold':>15}", "dim"))
    for label, column, style in (("Return a year", "Return a year", ".1%"), ("Worst fall", "Max drawdown", ".0%"),
                                 ("Sharpe", "Sharpe", ".2f"), ("Time in gold", "Time holding gold", ".0%")):
        print(f"{label:18}{format(result.loc['Crossover', column], style):>12}"
              f"{format(result.loc['Buy and hold', column], style):>15}")

    winner = dollars.idxmax()
    print("\n" + paint(f"{winner} won by ${dollars.max() - dollars.min():,.0f} for every $1,000.",
                       "good" if winner == "Crossover" else "bad"))
    print(f"50/200 ranked {rank} of the {pairs} pairs of averages tested over these years.")


def plot_report(table, result, bars):
    dollars = START_BALANCE * (1 + result["Total return"])
    winner, loser = dollars.idxmax(), dollars.idxmin()
    fig = plt.figure(figsize=(12, 9), layout="constrained")
    fig.suptitle(f"{winner} turned $1,000 into ${dollars[winner]:,.0f}. {loser} ended at ${dollars[loser]:,.0f}.",
                 x=0.01, ha="left", fontsize=17, fontweight="bold", color=PLUM)
    grid = fig.add_gridspec(2, 2, height_ratios=[3, 2])
    top, left = fig.add_subplot(grid[0, :]), fig.add_subplot(grid[1, 0])
    right = fig.add_subplot(grid[1, 1], sharey=left)

    panel(top, "Gold, one candle a week. Shaded while the rule owns gold")
    top.fill_between(table.index, 0, 1, where=table["Position"] == 1, transform=top.get_xaxis_transform(),
                     color="#fdf6dc", lw=0, zorder=0)
    candles.draw(top, candles.from_bars(bars.loc[table.index[0]:table.index[-1]], "W"))
    top.plot(table["Fast"], color=PLUM, lw=2, zorder=4, label="Fast average, 50 days")
    top.plot(table["Slow"], color=GOLD, lw=2, zorder=4, label="Slow average, 200 days")
    change = table["Position"].diff()
    for label, value, marker, color, side in (("Buy", 1, "^", candles.UP, -1), ("Sell", -1, "v", candles.DOWN, 1)):
        days = table[change == value]
        top.scatter(days.index, days["Price"] * (1 + side * 0.07), marker=marker, s=110, color=color,
                    edgecolor=PLUM, zorder=5, label=label)
    top.legend(loc="upper left", frameon=False, labelcolor=PLUM)

    for ax, name in ((left, "Buy and hold"), (right, "Crossover")):
        panel(ax, f"{name}: $1,000 became ${dollars[name]:,.0f}. One candle a month")
        ax.axhline(START_BALANCE, color=MUTED, lw=1, ls=":")
        candles.draw(ax, candles.from_line(START_BALANCE * (1 + table[name]).cumprod(), "ME", START_BALANCE))
    for ax in (top, left, right):
        ax.yaxis.set_major_formatter("${x:,.0f}")
    path = OUT / "crossover_report.png"
    fig.savefig(path, dpi=170)
    plt.close(fig)
    return path


def main():
    os.system("")  # turns on colours in older Windows terminals
    sys.stdout.reconfigure(encoding="utf-8")
    price = cached("XAU_2026", lambda: yahoo_gold(TO))
    # Averages start from earlier prices, so the signal is ready on the first day
    table = backtest(price).loc[FROM:TO]
    result = pd.DataFrame({name: summary(table[name]) for name in ("Crossover", "Buy and hold")}).T
    result["Time holding gold"] = [table["Position"].mean(), 1.0]
    pairs = pd.DataFrame({
        f"{f}/{s}": summary(backtest(price, f, s).loc[FROM:TO, "Crossover"])
        for f in (5, 10, 20, 50) for s in (50, 100, 150, 200) if f < s
    }).T
    trades = trade_list(table)

    OUT.mkdir(exist_ok=True)
    for name, t in {"result": result, "trades": trades, "pairs": pairs}.items():
        t.round(4).to_csv(OUT / f"crossover_{name}.csv")
    rank = int(pairs["Total return"].rank(ascending=False)["50/200"])
    print_report(table, result, trades, rank, len(pairs))
    chart = plot_report(table, result, cached_bars("XAU_daily", lambda: yahoo_bars(TO)))
    print(paint(f"\nChart: {chart}", "dim"))
    if sys.stdout.isatty():
        webbrowser.open(chart.as_uri())


if __name__ == "__main__":
    main()
