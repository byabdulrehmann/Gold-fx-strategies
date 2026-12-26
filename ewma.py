"""EWMA crossover study: python ewma.py. Prints the tables and writes them to results/."""
import matplotlib.pyplot as plt
import numpy as np
import pandas as pd
from matplotlib.colors import TwoSlopeNorm, LinearSegmentedColormap

import backtest as bt
from data import excess_returns, load
from study import BLUE, HOLDOUT, INK, MUTED, ORANGE, OUT, alpha, new_chart, plot_growth

FAST, SLOW = (5, 10, 20, 50), (50, 100, 150, 200)
PERIODS = {"Full": slice(None), "Design": slice(None, "2014-12-31"), "Held-out": slice(HOLDOUT, None)}


def plot_signal(returns):
    fig, ax = new_chart("The rule: hold gold while the fast average is above the slow one",
                        "Gold excess-return index with 50 and 200-day EWMAs, since 2019. Shaded: short gold.")
    fast, slow = bt.crossover_averages(returns, *bt.CROSSOVER)
    lines = pd.DataFrame({"Gold": (1 + returns).cumprod()["XAU"], "50-day EWMA": fast["XAU"],
                          "200-day EWMA": slow["XAU"]}).loc["2019":]
    for (name, line), color, width in zip(lines.items(), ("#b5b5b5", BLUE, ORANGE), (1, 2, 2)):
        ax.plot(line, color=color, lw=width, label=name)
    ax.fill_between(lines.index, 0, 1, where=lines["50-day EWMA"] < lines["200-day EWMA"],
                    transform=ax.get_xaxis_transform(), color="#eeeeee", lw=0, zorder=0)
    ax.legend(loc="upper left", frameon=False, labelcolor=MUTED)
    fig.savefig(OUT / "ewma_signal.png", dpi=200)
    plt.close(fig)


def plot_grid(grid, title):
    fig, axes = plt.subplots(1, 2, figsize=(10, 4.6), layout="constrained")
    fig.suptitle(title, x=0.01, ha="left", fontsize=14, fontweight="bold", color=INK)
    limit = grid[["Design", "Held-out"]].abs().max().max()
    cmap = LinearSegmentedColormap.from_list("diverging", [ORANGE, "#efefef", BLUE])
    for ax, (period, label) in zip(axes, {"Design": "2003 to 2014", "Held-out": "Held-out, 2015 to 2026"}.items()):
        table = grid[period].unstack()
        ax.imshow(table, cmap=cmap, norm=TwoSlopeNorm(0, -limit, limit), aspect="auto")
        for i, j in np.argwhere(table.notna().to_numpy()):
            ax.text(j, i, f"{table.iloc[i, j]:.2f}", ha="center", va="center", color=INK)
        ax.set_title(f"Sharpe after costs, {label}", loc="left", fontsize=10, color=MUTED)
        ax.set_xticks(range(len(table.columns)), table.columns)
        ax.set_yticks(range(len(table.index)), table.index)
        ax.set_xlabel("Slow span, days", color=MUTED)
        ax.set_ylabel("Fast span, days", color=MUTED)
        ax.tick_params(colors=MUTED, length=0)
        ax.spines[:].set_visible(False)
    fig.savefig(OUT / "ewma_grid.png", dpi=200)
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
    plot_grid(grids["gold"], "Gold: the best pair before 2015 was one of the worst afterwards")


if __name__ == "__main__":
    main()
