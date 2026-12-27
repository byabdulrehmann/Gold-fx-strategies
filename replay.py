"""Animated replay of the gold crossover, two weeks a frame: python replay.py."""
import sys
import webbrowser
from concurrent.futures import ProcessPoolExecutor
from functools import partial

import matplotlib.pyplot as plt
import numpy as np
import pandas as pd
from matplotlib.dates import DateFormatter, YearLocator
from PIL import Image

import candles
from crossover import FROM, START_BALANCE, TO, backtest, draw_gold
from data import cached, cached_bars, yahoo_bars, yahoo_gold
from study import GREY, OUT

WINDOW = pd.Timedelta(weeks=70)  # how much of the gold chart is on screen
NAMES = ("Crossover", "Buy and hold")


def draw_frame(table, balance, weeks, day):
    """The screen as it looked on `day`. Everything is cut there, so nothing later can show."""
    fig = plt.figure(figsize=(9, 6.4), dpi=100)
    seen, money, weeks = table.loc[:day], balance.loc[:day], weeks.loc[:day]
    day = seen.index[-1]
    left_edge = max(table.index[0], day - WINDOW)
    view = seen.loc[left_edge:]
    owns = seen["Position"].iloc[-1] == 1

    fig.text(0.07, 0.945, f"{day:%d %B %Y}", fontsize=12, fontweight="bold")
    status = "Holding gold" if owns else "In cash"
    if day == table.index[-1]:
        final = money.iloc[-1]
        status = f"{final.idxmax()} ahead by ${final.max() - final.min():,.0f}"
    fig.text(0.97, 0.945, status, fontsize=11, ha="right")
    grid = fig.add_gridspec(2, 2, height_ratios=[3, 2], left=0.07, right=0.97, top=0.885, bottom=0.05,
                            hspace=0.24, wspace=0.14)
    top = fig.add_subplot(grid[0, :])
    draw_gold(top, view, weeks.loc[left_edge:])
    top.set_xlim(left_edge, left_edge + WINDOW * 1.04)
    top.margins(y=0.18)
    top.autoscale_view(scalex=False)

    for i, name in enumerate(NAMES):
        ax = fig.add_subplot(grid[1, i])
        ax.set_title(f"{name}, ${money[name].iloc[-1]:,.0f}")
        ax.axhline(START_BALANCE, color=GREY, lw=0.6)
        candles.draw(ax, candles.from_line(money[name], "ME", START_BALANCE))
        # Both charts share a scale that zooms out as time passes
        ax.set_xlim(table.index[0], max(day, table.index[0] + pd.Timedelta(days=365)) + pd.Timedelta(days=30))
        ax.set_ylim(money.min().min() * 0.95, max(money.max().max(), START_BALANCE * 1.1) * 1.04)
        ax.xaxis.set_major_locator(YearLocator())
        ax.xaxis.set_major_formatter(DateFormatter("%Y"))
        ax.yaxis.set_major_formatter("{x:,.0f}")
    fig.canvas.draw()
    image = Image.fromarray(np.asarray(fig.canvas.buffer_rgba())).convert("RGB")
    plt.close(fig)
    return image


def main():
    table = backtest(cached("XAU_2026", lambda: yahoo_gold(TO))).loc[FROM:TO]
    balance = START_BALANCE * (1 + table[list(NAMES)]).cumprod()
    bars = cached_bars("XAU_daily", lambda: yahoo_bars(TO)).loc[table.index[0]:table.index[-1]]
    weeks = candles.from_bars(bars, "W-FRI")
    days = [*weeks.index[9:-1:2], weeks.index[-1]]

    print(f"Drawing {len(days)} frames. This takes a couple of minutes.", flush=True)
    with ProcessPoolExecutor(4) as pool:
        frames = list(pool.map(partial(draw_frame, table, balance, weeks), days, chunksize=8))
    palette = frames[-1].quantize(32)  # one shared palette stops colours flickering and keeps the file small
    frames = [f.quantize(palette=palette, dither=Image.Dither.NONE) for f in frames]
    path = OUT / "replay.gif"
    frames[0].save(path, save_all=True, append_images=frames[1:], loop=0,
                   duration=[110] * (len(frames) - 1) + [5000])
    print(f"Replay: {path} ({len(frames)} frames, {path.stat().st_size / 1e6:.1f} MB)")
    if sys.stdout.isatty():
        webbrowser.open(path.as_uri())


if __name__ == "__main__":
    main()
