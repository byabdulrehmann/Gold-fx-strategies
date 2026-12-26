"""Run the whole study: python study.py. Prints the tables and writes them to results/."""
from pathlib import Path

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np
import pandas as pd

import backtest as bt
from data import FX, excess_returns, load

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


def plot_growth(books, title, note, file):
    fig, ax = new_chart(title, f"Growth of $1 in excess of cash, after costs, log scale. Shaded: held-out period.{note}")
    growth = (1 + books).cumprod()
    ax.axvspan(pd.Timestamp(HOLDOUT), growth.index[-1], color="#f4f4f4", lw=0)
    for (name, line), color in zip(growth.items(), (BLUE, ORANGE)):
        ax.plot(line, color=color, lw=1.5)
        ax.annotate(f"{name}  ${line.iloc[-1]:.2f}", (line.index[-1], line.iloc[-1]), (6, 0),
                    textcoords="offset points", va="center", color=INK, fontsize=10)
    ax.set_yscale("log")
    limits = ax.get_ylim()
    ax.set_yticks([0.75, 1, 1.5, 2, 4, 8], ["$0.75", "$1", "$1.50", "$2", "$4", "$8"])
    ax.set_ylim(limits)  # ticks outside the data would stretch the axis
    ax.minorticks_off()
    ax.grid(axis="y", color=GRID, lw=0.8)
    fig.savefig(OUT / file, dpi=200)
    plt.close(fig)


def plot_carry_parts(parts):
    fig, ax = new_chart("Carry collected the interest, but price moves took most of it back",
                        "Cumulative contribution to carry returns, % of equity, not compounded. Shaded: held-out period.")
    total = 100 * parts.cumsum()
    ax.axvspan(pd.Timestamp(HOLDOUT), total.index[-1], color="#f4f4f4", lw=0)
    ax.axhline(0, color="#c2c2c2", lw=1)
    for (name, line), color in zip(total.items(), (BLUE, ORANGE, "#00b894", INK)):
        ax.plot(line, color=color, lw=1.5)
        ax.annotate(f"{name}  {line.iloc[-1]:+.0f}%", (line.index[-1], line.iloc[-1]), (6, 0),
                    textcoords="offset points", va="center", color=INK, fontsize=10)
    ax.grid(axis="y", color=GRID, lw=0.8)
    fig.savefig(OUT / "carry_parts.png", dpi=200)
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
    spot, rates = load()
    returns = excess_returns(spot, rates)
    fx = list(FX)
    fx_rates = rates.loc[returns.index, fx + ["USD"]]
    long_only = pd.DataFrame(1.0, returns.index, returns.columns)

    def trend(lookbacks=bt.LOOKBACKS, costs=1.0, assets=returns.columns):
        r = returns[assets]
        return bt.run(r, bt.target_weights(r, bt.trend_signal(r, lookbacks)), costs)

    def carry(signal, costs=1.0):
        return bt.run(returns[fx], bt.target_weights(returns[fx], signal), costs)

    ranks = bt.carry_signal(fx_rates)
    net, held = trend()
    carry_net, carry_held = carry(ranks)
    start = held.index[held.abs().sum(axis=1) > 0][0]
    gold = returns[["XAU"]]
    books = pd.DataFrame({
        "Trend": net.sum(axis=1),
        "Always long all": bt.run(returns, bt.target_weights(returns, long_only))[0].sum(axis=1),
        # 0.45 of the single-asset risk target gives about 18% volatility, matching the trend book
        "Always long gold": bt.run(gold, bt.target_weights(gold, long_only[["XAU"]] * 0.45))[0]["XAU"],
        "Trend, FX only": trend(assets=fx)[0].sum(axis=1),
        "Carry, FX only": carry_net.sum(axis=1),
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
    subsets = sharpes({"Gold only": trend(assets=["XAU"])[0], "FX only": trend(assets=fx)[0]})
    by_asset = pd.DataFrame({p: net.loc[start:].loc[w].mean() * bt.DAYS for p, w in periods.items()})
    pairs = [("Trend", "Always long all"), ("Trend", "Always long gold"), ("Carry, FX only", "Trend, FX only")]
    alphas = pd.DataFrame({
        (p, f"{a} vs {b}"): dict(zip(["Alpha", "t-stat", "Beta"], alpha(books[a].loc[w], books[b].loc[w])))
        for p, w in periods.items() for a, b in pairs
    }).T

    gap = fx_rates[fx].sub(fx_rates["USD"], axis=0)
    carry_variants = sharpes({
        **{f"{m}x costs": carry(ranks, m)[0] for m in (0, 1, 2, 4)},
        "Top 3 vs bottom 3": carry((ranks > 0.4).astype(float) - (ranks < -0.4))[0],
        "Each against the dollar": carry(np.sign(gap))[0],
        **{f"Without {c}": carry_net.drop(columns=c) for c in fx},
    })
    # Same positions, with the return split into what moved the account
    price = carry_held * spot[fx].pct_change().loc[returns.index]
    interest = carry_held * returns[fx] - price
    parts = {"Interest": interest, "Price moves": price, "Costs": carry_net - carry_held * returns[fx]}
    carry_parts = pd.DataFrame({
        p: {k: d.sum(axis=1).loc[start:].loc[w].mean() * bt.DAYS for k, d in parts.items()} for p, w in periods.items()
    })
    correlation = pd.Series({
        p: books["Carry, FX only"].loc[w].corr(books["Trend, FX only"].loc[w]) for p, w in periods.items()
    }, name="Carry vs trend correlation").to_frame()

    OUT.mkdir(exist_ok=True)
    tables = {"performance": main_table, "alpha": alphas, "costs": costs, "lookbacks": lookbacks,
              "subsets": subsets, "by_asset": by_asset, "carry_variants": carry_variants,
              "carry_parts": carry_parts, "correlation": correlation}
    for name, table in tables.items():
        table.round(4).to_csv(OUT / f"{name}.csv")
        print(f"\n{name}\n{table.round(3).to_string()}")
    print(f"\n{start:%Y-%m-%d} to {held.index[-1]:%Y-%m-%d}")
    for name, h in {"Trend": held.loc[start:], "Carry": carry_held.loc[start:]}.items():
        print(f"{name}: average gross exposure {h.abs().sum(axis=1).mean():.2f}x, "
              f"turnover {h.diff().abs().sum(axis=1).mean() * bt.DAYS:.0f}x equity a year")
    plot_growth(books[["Trend", "Always long gold"]],
                "Trend-following looked fine until 2014, then gave it all back", "", "growth.png")
    plot_growth(books[["Trend, FX only", "Carry, FX only"]],
                "Neither strategy made money on currencies",
                "\nCarry runs at about half the volatility of trend.", "carry_vs_trend.png")
    split = pd.DataFrame({k: d.sum(axis=1) for k, d in parts.items()}).loc[start:]
    plot_carry_parts(split.assign(Net=split.sum(axis=1)))
    plot_lookbacks(lookbacks)


if __name__ == "__main__":
    main()
