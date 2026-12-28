"""EWMA crossover against buy and hold on daily gold prices: python crossover.py."""
import sys
import webbrowser

import matplotlib.pyplot as plt
import pandas as pd

import backtest as bt
import candles
from data import cached, cached_bars, yahoo_bars, yahoo_gold
from study import GREY, LINE, OUT, SHADE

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


def print_report(table, result, trades, rank, pairs):
    print(f"EWMA 50/200 crossover on gold, daily candles, {table.index[0]:%d %b %Y} to {table.index[-1]:%d %b %Y}")

    print("\nExample with made-up prices")
    print(f"{'':8}{'Price':>8}{'Fast':>9}{'Slow':>9}  Signal")
    for day, row in averages_example().iterrows():
        print(f"{day:8}{row['Price']:>8.0f}{row['Fast']:>9.1f}{row['Slow']:>9.1f}  {row['Signal']}")

    print(f"\nTrades\n{'From':13}{'To':13}{'Days':>5}{'Return':>9}")
    for _, t in trades.iterrows():
        print(f"{t['First day held']:%d %b %Y}  {t['Last day held']:%d %b %Y}  {t['Days']:>5}{t['Return']:>+9.1%}"
              f"{'  open' if t['Status'] == 'open' else ''}")

    print(f"\nResult\n{'':18}{'Crossover':>12}{'Buy and hold':>15}")
    dollars = START_BALANCE * (1 + result["Total return"])
    print(f"{'$1,000 became':18}{dollars['Crossover']:>12,.0f}{dollars['Buy and hold']:>15,.0f}")
    for label, column, style in (("Return a year", "Return a year", ".1%"), ("Max drawdown", "Max drawdown", ".1%"),
                                 ("Sharpe", "Sharpe", ".2f"), ("Time in gold", "Time holding gold", ".0%")):
        print(f"{label:18}{format(result.loc['Crossover', column], style):>12}"
              f"{format(result.loc['Buy and hold', column], style):>15}")
    print(f"\n50/200 ranked {rank} of {pairs} pairs by total return.")


def plot_report(table, result, bars):
    dollars = START_BALANCE * (1 + result["Total return"])
    fig = plt.figure(figsize=(11, 8), layout="constrained")
    fig.suptitle("Gold and the EWMA 50/200 crossover, January 2021 to December 2026", x=0.01, ha="left")
    grid = fig.add_gridspec(2, 2, height_ratios=[3, 2])
    top, left = fig.add_subplot(grid[0, :]), fig.add_subplot(grid[1, 0])
    right = fig.add_subplot(grid[1, 1], sharey=left)

    weeks = candles.from_bars(bars.loc[table.index[0]:table.index[-1]], "W-FRI")
    draw_gold(top, table, weeks)
    for ax, name in ((left, "Crossover"), (right, "Buy and hold")):
        ax.set_title(f"{name}, $1,000 to ${dollars[name]:,.0f}, monthly")
        ax.axhline(START_BALANCE, color=GREY, lw=0.6)
        candles.draw(ax, candles.from_line(START_BALANCE * (1 + table[name]).cumprod(), "ME", START_BALANCE))
        ax.yaxis.set_major_formatter("{x:,.0f}")
    path = OUT / "crossover_report.png"
    fig.savefig(path, dpi=170)
    plt.close(fig)
    return path


def draw_gold(ax, table, weeks):
    """Weekly gold candles with both averages, shaded while the rule holds gold, and every trade marked."""
    ax.set_title("Gold, US dollars an ounce. Tested on daily candles, drawn weekly. Shaded: holding gold")
    ax.fill_between(table.index, 0, 1, where=table["Position"] == 1, transform=ax.get_xaxis_transform(),
                    color=SHADE, lw=0, zorder=0)
    candles.draw(ax, weeks)
    ax.plot(table["Fast"], color=LINE, lw=1.1, zorder=4, label="EWMA 50")
    ax.plot(table["Slow"], color=LINE, lw=1.1, ls="--", zorder=4, label="EWMA 200")
    change = table["Position"].diff()
    for text, value, edge, marker, side in (("Buy", 1, "Low", "^", -1), ("Sell", -1, "High", "v", 1)):
        for when in table.index[change == value]:
            price = weeks.loc[when:, edge].iloc[0]  # that week's candle, so the mark stays clear of it
            ax.annotate(text, (when, price), (0, side * 20), textcoords="offset points", ha="center", va="center",
                        fontsize=8, zorder=6, annotation_clip=True,
                        bbox={"fc": "white", "ec": "none", "alpha": 0.8, "pad": 0.8})
            ax.annotate("", (when, price), (0, side * 15), textcoords="offset points", annotation_clip=True, zorder=6,
                        arrowprops={"arrowstyle": "-|>", "color": candles.INK, "lw": 0.8, "shrinkA": 0, "shrinkB": 2})
    ax.margins(y=0.1)
    ax.legend(loc="upper left", ncols=2)
    ax.yaxis.set_major_formatter("{x:,.0f}")


def main():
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
    print(f"Chart: {chart}")
    if sys.stdout.isatty():
        webbrowser.open(chart.as_uri())


if __name__ == "__main__":
    main()
