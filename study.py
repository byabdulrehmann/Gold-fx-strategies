"""Run the whole study: python study.py. Prints the tables and writes them to results/."""
from pathlib import Path

import matplotlib

matplotlib.use("Agg")
matplotlib.rcParams.update({
    "text.parse_math": False,  # two dollar signs in a title are prices, not maths
    "font.family": "sans-serif", "font.sans-serif": ["Arial", "DejaVu Sans"], "font.size": 9,
    "axes.titlesize": 10, "axes.titlelocation": "left", "figure.titlesize": 12, "figure.titleweight": "bold",
    "axes.edgecolor": "#8c8c8c", "axes.linewidth": 0.6, "axes.axisbelow": True,
    "axes.grid": True, "axes.grid.axis": "y", "grid.color": "#e3e3e3", "grid.linewidth": 0.5,
    "xtick.direction": "in", "ytick.direction": "in", "xtick.color": "#8c8c8c", "ytick.color": "#8c8c8c",
    "xtick.labelcolor": "#1a1a1a", "ytick.labelcolor": "#1a1a1a",
    "legend.frameon": False,
})
import matplotlib.pyplot as plt
import numpy as np
import pandas as pd

import backtest as bt
import candles
from data import FX, excess_returns, load

OUT = Path(__file__).parent / "results"
HOLDOUT = "2015-01-01"
LINE, GREY, SHADE = "#1f3b5c", "#6b6b6b", "#f2f2f2"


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




def new_chart(title, subtitle):
    fig, ax = plt.subplots(figsize=(10, 5.2), layout="constrained")
    fig.suptitle(title, x=0.01, ha="left")
    ax.set_title(subtitle, fontsize=9, color=GREY)
    return fig, ax


def panels(rows, columns, title, subtitle, figsize):
    fig, axes = plt.subplots(rows, columns, figsize=figsize, sharex=True, sharey=True, layout="constrained")
    fig.suptitle(f"{title}\n", x=0.01, ha="left", linespacing=1.7)
    fig.text(0.01, 0.985 - 0.25 / figsize[1], subtitle, color=GREY, va="top")
    return fig, axes.flat


def plot_growth(books, title, note, file):
    fig, axes = panels(1, 2, title, "$1,000 in excess of cash, after costs, log scale. Tested on daily prices, drawn quarterly. "
                       f"Shaded from 2015: held-out period.{note}", (12, 5.6))
    balance = 1000 * (1 + books).cumprod()
    for ax, (name, line) in zip(axes, balance.items()):
        ax.set_title(f"{name}, ${line.iloc[-1]:,.0f}")
        ax.axvspan(pd.Timestamp(HOLDOUT), line.index[-1], color=SHADE, lw=0)
        candles.draw(ax, candles.from_line(line, "QE", 1000))
        ax.set_yscale("log")
    low, high = ax.get_ylim()
    ticks = [t for t in (250, 500, 750, 1000, 1500, 2000, 4000, 8000) if low < t < high]
    ax.set_yticks(ticks, [f"{t:,}" for t in ticks])
    ax.minorticks_off()
    fig.savefig(OUT / file, dpi=200)
    plt.close(fig)


def plot_shift(table, title, file):
    """One candle per setting: opens at the Sharpe before 2015 and closes at the Sharpe after it."""
    fig, ax = new_chart(title, "Daily prices, after costs. Open is 2003 to 2014, close is 2015 to 2026. Filled candles fell, hollow ones rose.")
    ohlc = pd.DataFrame({"Open": table["Design"], "Close": table["Held-out"]})
    ohlc["High"], ohlc["Low"] = ohlc.max(axis=1), ohlc.min(axis=1)
    x = np.arange(len(ohlc))
    candles.draw(ax, ohlc, x, width=0.3)
    for i, row in enumerate(ohlc.itertuples()):
        down = row.Close < row.Open
        for value, above in ((row.Open, down), (row.Close, not down)):
            ax.annotate(f"{value:.2f}", (i, value), (0, 4 if above else -4), textcoords="offset points", ha="center",
                        va="bottom" if above else "top", fontsize=8)
    ax.axhline(0, color=GREY, lw=0.6, zorder=1)
    ax.set_xticks(x, ohlc.index)
    ax.margins(y=0.1)
    fig.savefig(OUT / file, dpi=200)
    plt.close(fig)


def plot_carry_parts(parts):
    fig, axes = panels(2, 2, "Carry return by source",
                       "Running total, % of equity, not compounded. Tested on daily prices, drawn quarterly. Shaded from 2015: held-out period.",
                       (12, 7.6))
    for ax, (name, line) in zip(axes, (100 * parts.cumsum()).items()):
        ax.set_title(f"{name}, {line.iloc[-1]:+.0f}%")
        ax.axvspan(pd.Timestamp(HOLDOUT), line.index[-1], color=SHADE, lw=0)
        ax.axhline(0, color=GREY, lw=0.6, zorder=1)
        candles.draw(ax, candles.from_line(line, "QE", 0))
    fig.savefig(OUT / "carry_parts.png", dpi=200)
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
                "Trend and always long gold, 2003 to 2026", "", "growth.png")
    plot_growth(books[["Trend, FX only", "Carry, FX only"]],
                "Trend and carry on currencies, 2003 to 2026",
                " Carry runs at about half the volatility of trend.", "carry_vs_trend.png")
    split = pd.DataFrame({k: d.sum(axis=1) for k, d in parts.items()}).loc[start:]
    plot_carry_parts(split.assign(Net=split.sum(axis=1)))
    plot_shift(lookbacks, "Trend Sharpe ratio by lookback", "lookbacks.png")


if __name__ == "__main__":
    main()
