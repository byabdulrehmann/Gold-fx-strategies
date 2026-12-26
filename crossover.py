"""EWMA crossover against buy and hold on daily gold prices: python crossover.py."""
import matplotlib.pyplot as plt
import pandas as pd

import backtest as bt
from data import cached, yahoo_gold
from study import BLUE, GRID, INK, MUTED, ORANGE, OUT, new_chart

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


def plot_signals(table):
    fig, ax = new_chart("Buy when the 50-day EWMA crosses above the 200-day, sell when it drops back under",
                        "Daily gold price in dollars. Shaded: holding gold.")
    ax.plot(table["Price"], color="#b5b5b5", lw=1, label="Gold")
    ax.plot(table["Fast"], color=BLUE, lw=2, label="50-day EWMA")
    ax.plot(table["Slow"], color=ORANGE, lw=2, label="200-day EWMA")
    ax.fill_between(table.index, 0, 1, where=table["Position"] == 1, transform=ax.get_xaxis_transform(),
                    color="#eef4fd", lw=0, zorder=0)
    change = table["Position"].diff()
    for label, value, marker in (("Buy", 1, "^"), ("Sell", -1, "v")):
        days = table[change == value]
        ax.scatter(days.index, days["Price"], marker=marker, s=80, color=INK, edgecolor="white", zorder=4, label=label)
    ax.yaxis.set_major_formatter("${x:,.0f}")
    ax.grid(axis="y", color=GRID, lw=0.8)
    ax.legend(loc="upper left", frameon=False, labelcolor=MUTED)
    fig.savefig(OUT / "crossover_signals.png", dpi=200)
    plt.close(fig)


def plot_result(table, title):
    fig, ax = new_chart(title, "Growth of $1 in gold after costs, log scale")
    for name, color in (("Crossover", BLUE), ("Buy and hold", ORANGE)):
        line = (1 + table[name]).cumprod()
        ax.plot(line, color=color, lw=1.8)
        ax.annotate(f"{name}  ${line.iloc[-1]:.2f}", (line.index[-1], line.iloc[-1]), (6, 0),
                    textcoords="offset points", va="center", color=INK, fontsize=10)
    ax.set_yscale("log")
    limits = ax.get_ylim()
    ax.set_yticks([0.8, 1, 1.5, 2, 3], ["$0.80", "$1", "$1.50", "$2", "$3"])
    ax.minorticks_off()
    ax.set_ylim(limits)
    ax.grid(axis="y", color=GRID, lw=0.8)
    fig.savefig(OUT / "crossover_growth.png", dpi=200)
    plt.close(fig)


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

    OUT.mkdir(exist_ok=True)
    tables = {"crossover_result": result, "crossover_trades": trade_list(table), "crossover_pairs": pairs}
    for name, t in tables.items():
        t.round(4).to_csv(OUT / f"{name}.csv")
        print(f"\n{name}\n{t.round(3).to_string()}")
    print(f"\n{table.index[0]:%Y-%m-%d} to {table.index[-1]:%Y-%m-%d}, {len(table)} trading days")
    plot_signals(table)
    plot_result(table, "Buy and hold beat the 50/200 crossover on gold")


if __name__ == "__main__":
    main()
