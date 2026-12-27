"""Candlestick drawing shared by every chart. A hollow candle closed at or above its open, a filled one below."""
import numpy as np
import pandas as pd
from matplotlib.collections import PolyCollection
from matplotlib.dates import date2num

INK = "#1a1a1a"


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


def draw(ax, candles, x=None, width=0.7):
    x = candles.index if x is None else x
    if isinstance(x, pd.DatetimeIndex):
        x = date2num(x)
        ax.xaxis_date()
    ax.vlines(x, candles["Low"], candles["High"], color=INK, lw=0.7, zorder=2)
    half = width / 2 * np.diff(x).min()
    bodies = [[(i - half, o), (i - half, c), (i + half, c), (i + half, o)]
              for i, o, c in zip(x, candles["Open"], candles["Close"])]
    fill = np.where(candles["Close"] >= candles["Open"], "white", INK)
    ax.add_collection(PolyCollection(bodies, facecolors=fill, edgecolors=INK, lw=0.7, zorder=3))
    ax.autoscale_view()
