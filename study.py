"""Run the whole study: python study.py. Prints the tables and writes them to results/."""
from pathlib import Path

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np
import pandas as pd

import backtest as bt
from data import excess_returns, load

OUT = Path(__file__).parent / "results"
HOLDOUT = "2015-01-01"


def alpha(y, x):
    """Annual return of y not explained by x, with a Newey-West t-statistic (21 lags)."""
    X = np.column_stack([np.ones(len(x)), x])
    inv = np.linalg.inv(X.T @ X)
    beta = inv @ X.T @ y.to_numpy()
    u = X * (y.to_numpy() - X @ beta)[:, None]
    S = u.T @ u
    for lag in range(1, 22):
        g = u[lag:].T @ u[:-lag]
        S += (1 - lag / 22) * (g + g.T)
    return beta[0] * bt.DAYS, beta[0] / np.sqrt((inv @ S @ inv)[0, 0]), beta[1]


BLUE, ORANGE, INK, MUTED, GRID = "#257de0", "#f47230", "#191919", "#666666", "#e7e7e7"


def new_chart(title, subtitle):
    fig, ax = plt.subplots(figsize=(10, 5.2), layout="constrained")
    fig.suptitle(title, x=0.01, ha="left", fontsize=14, fontweight="bold", color=INK)
    ax.set_title(subtitle, loc="left", fontsize=10, color=MUTED, pad=12)
    ax.spines[:].set_visible(False)
    ax.tick_params(colors=MUTED, length=0)
    ax.set_axisbelow(True)
    return fig, ax


def plot_growth(books):
    fig, ax = new_chart("Trend-following looked fine until 2014, then gave it all back",
                        "Growth of $1 in excess of cash, after costs, log scale. Shaded: held-out period.")
    growth = (1 + books).cumprod()
    ax.axvspan(pd.Timestamp(HOLDOUT), growth.index[-1], color="#f4f4f4", lw=0)
    for (name, line), color in zip(growth.items(), (BLUE, ORANGE)):
        ax.plot(line, color=color, lw=1.5)
        ax.annotate(f"{name}  ${line.iloc[-1]:.2f}", (line.index[-1], line.iloc[-1]), (6, 0),
                    textcoords="offset points", va="center", color=INK, fontsize=10)
    ax.set_yscale("log")
    ax.set_yticks([0.5, 1, 2, 4, 8], ["$0.50", "$1", "$2", "$4", "$8"])
    ax.minorticks_off()
    ax.grid(axis="y", color=GRID, lw=0.8)
    fig.savefig(OUT / "growth.png", dpi=200)
    plt.close(fig)


def plot_lookbacks(table):
    fig, ax = new_chart("The collapse is not down to one unlucky lookback",
                        "Sharpe ratio after costs for each single lookback, before and after 2015")
    y = np.arange(len(table))
    ax.hlines(y, table["Held-out"], table["Design"], color="#c2c2c2", lw=2)
    ax.scatter(table["Design"], y, s=70, color=BLUE, edgecolor="white", lw=1.5, zorder=3, label="Design, 2003 to 2014")
    ax.scatter(table["Held-out"], y, s=70, color=ORANGE, edgecolor="white", lw=1.5, zorder=3, label="Held-out, 2015 to 2026")
    ax.axvline(0, color="#c2c2c2", lw=1, zorder=1)
    ax.set_yticks(y, table.index)
    ax.invert_yaxis()
    ax.grid(axis="x", color=GRID, lw=0.8)
    ax.legend(loc="upper center", bbox_to_anchor=(0.5, -0.06), ncol=2, frameon=False, labelcolor=MUTED)
    fig.savefig(OUT / "lookbacks.png", dpi=200)
    plt.close(fig)


def main():
    returns = excess_returns(*load())
    long_only = pd.DataFrame(1.0, returns.index, returns.columns)

    def trend(lookbacks=bt.LOOKBACKS, costs=1.0, assets=returns.columns):
        r = returns[assets]
        return bt.run(r, bt.target_weights(r, bt.trend_signal(r, lookbacks)), costs)

    net, held = trend()
    start = held.index[held.abs().sum(axis=1) > 0][0]
    gold = returns[["XAU"]]
    books = pd.DataFrame({
        "Trend": net.sum(axis=1),
        "Always long all": bt.run(returns, bt.target_weights(returns, long_only))[0].sum(axis=1),
        # 0.45 of the single-asset risk target gives about 18% volatility, matching the trend book
        "Always long gold": bt.run(gold, bt.target_weights(gold, long_only[["XAU"]] * 0.45))[0]["XAU"],
    }).loc[start:]
    periods = {"Full": slice(None), "Design": slice(None, "2014-12-31"), "Held-out": slice(HOLDOUT, None)}

    rows = {}
    for p, when in periods.items():
        for name, daily in books.loc[when].items():
            low, high = bt.sharpe_interval(daily)
            rows[p, name] = {**bt.stats(daily), "Sharpe low": low, "Sharpe high": high}
    main_table = pd.DataFrame(rows).T

    def sharpes(variants):
        return pd.DataFrame({
            v: {p: bt.stats(d.sum(axis=1).loc[start:].loc[when])["Sharpe"] for p, when in periods.items()}
            for v, d in variants.items()
        }).T

    costs = sharpes({f"{m}x costs": trend(costs=m)[0] for m in (0, 1, 2, 4)})
    lookbacks = sharpes({f"{n} days": trend((n,))[0] for n in (21, 42, 63, 126, 189, 252)})
    subsets = sharpes({"Gold only": trend(assets=["XAU"])[0], "FX only": trend(assets=list(returns.columns[1:]))[0]})
    by_asset = pd.DataFrame({p: net.loc[start:].loc[w].mean() * bt.DAYS for p, w in periods.items()})
    alphas = pd.DataFrame({
        (p, f"vs {b.lower()}"): dict(zip(["Alpha", "t-stat", "Beta"], alpha(books["Trend"].loc[w], books[b].loc[w])))
        for p, w in periods.items() for b in books.columns[1:]
    }).T

    OUT.mkdir(exist_ok=True)
    tables = {"performance": main_table, "alpha": alphas, "costs": costs, "lookbacks": lookbacks,
              "subsets": subsets, "by_asset": by_asset}
    for name, table in tables.items():
        table.round(4).to_csv(OUT / f"{name}.csv")
        print(f"\n{name}\n{table.round(3).to_string()}")
    traded = held.loc[start:].diff().abs().sum(axis=1).mean() * bt.DAYS
    print(f"\n{start:%Y-%m-%d} to {held.index[-1]:%Y-%m-%d}. "
          f"Average gross exposure {held.loc[start:].abs().sum(axis=1).mean():.2f}x, turnover {traded:.0f}x equity a year")
    plot_growth(books[["Trend", "Always long gold"]])
    plot_lookbacks(lookbacks)


if __name__ == "__main__":
    main()
