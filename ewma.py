"""EWMA crossover study: python ewma.py. Prints the tables and writes them to results/."""
import matplotlib.pyplot as plt
import pandas as pd

import backtest as bt
import candles
from crossover import GOLD, PLUM
from data import excess_returns, load
from study import HOLDOUT, MUTED, OUT, alpha, new_chart, plot_growth, plot_shift

FAST, SLOW = (5, 10, 20, 50), (50, 100, 150, 200)
PERIODS = {"Full": slice(None), "Design": slice(None, "2014-12-31"), "Held-out": slice(HOLDOUT, None)}


def plot_signal(returns):
    fig, ax = new_chart("The rule: hold gold while the fast average is above the slow one",
                        "Gold excess-return index, one candle a week since 2019. Shaded: short gold.")
    fast, slow = (a["XAU"].loc["2019":] for a in bt.crossover_averages(returns, *bt.CROSSOVER))
    index = (1 + returns["XAU"]).cumprod()
    candles.draw(ax, candles.from_line(index.loc["2019":], "W", index.loc[:"2018"].iloc[-1]))
    ax.plot(fast, color=PLUM, lw=1.8, zorder=4, label="50-day EWMA")
    ax.plot(slow, color=GOLD, lw=1.8, zorder=4, label="200-day EWMA")
    ax.fill_between(fast.index, 0, 1, where=fast < slow, transform=ax.get_xaxis_transform(), color="#eeeeee", lw=0, zorder=0)
    ax.legend(loc="upper left", frameon=False, labelcolor=MUTED)
    fig.savefig(OUT / "ewma_signal.png", dpi=200)
    plt.close(fig)


def main():
    returns = excess_returns(*load())
    gold = returns[["XAU"]]

    def book(r, signal, scale=1.0, costs=1.0):
        return bt.run(r, bt.target_weights(r, signal * scale), costs)[0].sum(axis=1)

    # 0.45 of the single-asset risk target gives gold about 18% volatility, as in study.py
    long_gold = pd.DataFrame(1.0, gold.index, gold.columns)
    cross = bt.crossover_signal(gold)
    all_books = pd.DataFrame({
        "EWMA, gold": book(gold, cross, 0.45),
        "EWMA, all 8 markets": book(returns, bt.crossover_signal(returns)),
        "Always long gold": book(gold, long_gold, 0.45),
        "EWMA, gold, long or flat": book(gold, cross.clip(lower=0), 0.45),
        "EWMA, gold, no costs": book(gold, cross, 0.45, 0),
        "EWMA, all 8 markets, no costs": book(returns, bt.crossover_signal(returns), costs=0),
        "Trend, all 8 markets": book(returns, bt.trend_signal(returns)),
    })
    start = all_books.index[(all_books["EWMA, all 8 markets"] != 0)][0]
    books = all_books.loc[start:]

    rows = {}
    for p, when in PERIODS.items():
        for name, daily in books.loc[when].items():
            low, high = bt.sharpe_interval(daily)
            rows[p, name] = {**bt.stats(daily), "Sharpe low": low, "Sharpe high": high}
    performance = pd.DataFrame(rows).T
    alphas = pd.DataFrame({
        p: dict(zip(["Alpha", "t-stat", "Beta"], alpha(books["EWMA, gold"].loc[w], books["Always long gold"].loc[w])))
        for p, w in PERIODS.items()
    }).T

    grids = {}
    for market, r in {"gold": gold, "all": returns}.items():
        grids[market] = pd.DataFrame({
            (f, s): {p: bt.stats(book(r, bt.crossover_signal(r, f, s)).loc[start:].loc[w])["Sharpe"]
                     for p, w in PERIODS.items()}
            for f in FAST for s in SLOW if f < s
        }).T.rename_axis(["Fast", "Slow"])

    OUT.mkdir(exist_ok=True)
    tables = {"ewma_performance": performance, "ewma_alpha": alphas,
              "ewma_grid_gold": grids["gold"], "ewma_grid_all": grids["all"]}
    for name, table in tables.items():
        table.round(4).to_csv(OUT / f"{name}.csv")
        print(f"\n{name}\n{table.round(3).to_string()}")
    for market, g in grids.items():
        best = g["Design"].idxmax()
        print(f"\n{market}: best pair before 2015 was {best[0]}/{best[1]}, Sharpe {g.loc[best, 'Design']:.2f}. "
              f"Held-out {g.loc[best, 'Held-out']:.2f}, ranked {int(g['Held-out'].rank(ascending=False)[best])} "
              f"of {len(g)}. Rank correlation {g['Design'].rank().corr(g['Held-out'].rank()):.2f}")
    flips = (cross["XAU"].loc[start:].diff().abs() > 0).sum()
    print(f"\nGold crossovers from {start:%Y-%m-%d}: {flips}")
    plot_signal(gold)
    plot_growth(books[["EWMA, gold", "Always long gold"]],
                "The 50/200 crossover kept up with gold until 2014, then fell far behind", "", "ewma_growth.png")
    pairs = grids["gold"].set_axis([f"{f}/{s}" for f, s in grids["gold"].index])
    plot_shift(pairs, "Gold: the best pair before 2015 was one of the worst afterwards", "ewma_grid.png")


if __name__ == "__main__":
    main()
