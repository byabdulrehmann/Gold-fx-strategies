"""Candlestick drawing shared by every chart. A candle is green when it closes at or above its open."""
import numpy as np
import pandas as pd

UP, DOWN = "#0a9e80", "#c22a17"


def from_line(line, freq, start):
    """Candles for a balance or index. Each one opens where the previous one closed."""
    grouped = line.resample(freq)
    close = grouped.last().ffill()  # a period with no values stays flat
    open_ = close.shift(fill_value=start)
    ends = pd.concat([open_, close], axis=1)
    return pd.DataFrame({"Open": open_, "High": pd.concat([grouped.max(), ends], axis=1).max(axis=1),
                         "Low": pd.concat([grouped.min(), ends], axis=1).min(axis=1), "Close": close})


def from_bars(bars, freq):
    return bars.resample(freq).agg({"Open": "first", "High": "max", "Low": "min", "Close": "last"}).dropna()


def draw(ax, candles, x=None):
    x = candles.index if x is None else x
    ax.use_sticky_edges = False  # keeps a margin around the first and lowest candles
    color = np.where(candles["Close"] >= candles["Open"], UP, DOWN)
    width = 0.7 * (x[1:] - x[:-1]).min()
    ax.vlines(x, candles["Low"], candles["High"], color=color, lw=0.9, zorder=2)
    # The edge keeps a candle visible when it opens and closes at the same value
    ax.bar(x, candles["Close"] - candles["Open"], width, candles["Open"], color=color, edgecolor=color, lw=0.7, zorder=3)
