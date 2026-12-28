# Gold and FX strategy backtests

Backtests of an EWMA crossover on gold, simple day-trading rules on gold, and trend and carry on gold and currencies. None of them showed a reliable edge after costs.

| Test | Timeframe | Period | Result |
|---|---|---|---|
| EWMA 50/200 on gold | Daily candles | January 2021 to December 2026 | $1,000 became $1,431. Buy and hold: $1,924 |
| Day trading gold, Asian session | 15-minute candles | January 2021 to December 2026 | $1,000 became $91 to $115 |
| Day trading gold, New York session | 15-minute candles | January 2021 to December 2026 | $1,000 became $304 to $1,018 |
| EWMA, trend and carry, long and short | Daily prices, traded weekly | 2003 to 2026, result from 2015 on | Sharpe between -0.33 and 0.07 |

All results are after costs. Data ends on 24 December 2026.

Some charts group the data into weekly, monthly or quarterly candles to stay readable. The tests themselves use the timeframes above.

In the charts, hollow candles closed at or above their open and filled candles closed below it. Balance candles open at the previous close.

## 1. EWMA crossover on gold

Timeframe: daily candles, January 2021 to December 2026.

![Replay of the crossover, 2021 to 2026](results/replay.gif)

Rules:

1. Buy when the 50-day EWMA crosses above the 200-day EWMA.
2. Sell and hold cash when it crosses back below.
3. Shift every signal one day, so each position uses only the previous close.
4. Pay 2 basis points per buy or sell. Cash earns nothing.

![Crossover and buy and hold](results/crossover_report.png)

| | Crossover | Buy and hold |
|---|---|---|
| Total return | 43% | 92% |
| Return a year | 6.2% | 11.6% |
| Volatility | 16.9% | 19.0% |
| Sharpe (95% interval) | 0.44 (-0.29 to 1.17) | 0.67 (-0.05 to 1.39) |
| Max drawdown | -34% | -34% |
| Time in gold | 77% | 100% |

The rule lost money on all four trades it held in 2021 and 2022, when gold moved sideways. One of the seven trades, October 2023 to July 2026, made 106%. The other six together lost money. The rule was still holding gold for most of the 2026 fall, so it did not reduce the drawdown.

Shifting signals by two days gives 52% and paying interest on cash gives 48%. 50/200 was the worst of 15 pairs over this period, and five pairs beat buy and hold, but that is only known afterwards.

## 2. Day trading gold with $1,000

Timeframe: 15-minute candles, January 2021 to December 2026.

![Balance by session and rule](results/sessions.png)

| | Final balance | Win rate | Max drawdown | Longest losing run | Trades taken |
|---|---|---|---|---|---|
| Asian, breakout | $115 | 32% | -89% | 18 | 50% |
| Asian, crossover | $99 | 28% | -92% | 23 | 38% |
| Asian, always buy | $91 | 28% | -91% | 20 | 35% |
| New York, breakout | $1,018 | 44% | -30% | 10 | 75% |
| New York, crossover | $387 | 40% | -63% | 9 | 53% |
| New York, always buy | $304 | 40% | -70% | 12 | 46% |
| Buy gold and wait | $1,924 | | -34% | | |

Trades were skipped when the smallest lot was too large for the account. The New York breakout depends on this: taking every trade at 1% risk would have left $662. Flat lines in the chart are accounts too small to trade.

Rules, committed before the first run:

- Hours are 08:00 to 16:00 local time in Tokyo and New York. One trade a day at most, closed by the end of the session.
- Breakout: after the first hour, follow the first 15-minute close outside that hour's range. The stop is on the other side of the range.
- Crossover: after the first hour, buy if the 50-bar EWMA is above the 200-bar EWMA, otherwise sell short. The stop is one first-hour range away.
- Always buy: the crossover rule, always long, as a benchmark.
- Risk 1% of the balance per trade in steps of 0.01 lot (one ounce). If that is less than one ounce, trade one ounce only when it risks 2% or less. Maximum leverage is 20.
- Costs are 2 basis points on entry and on exit.

![Latest breakout trade in each session](results/sessions_trades.png)

### Costs

| Average result per trade | No costs | 1 bp a side | 2 bps a side | 4 bps a side |
|---|---|---|---|---|
| Asian, breakout | 0.00% | -0.12% | -0.24% | -0.49% |
| Asian, crossover | 0.06% | -0.10% | -0.25% | -0.57% |
| New York, breakout | 0.06% | 0.02% | -0.02% | -0.11% |
| New York, crossover | 0.05% | 0.00% | -0.04% | -0.14% |

Half the measured spread was about 1 basis point. At that cost the best rule, the New York breakout, has a t-statistic of 0.6.

### Session size in 2026

| Median, per ounce | Asian | New York |
|---|---|---|
| First-hour range | $14.13 | $25.30 |
| Whole-session range | $53.88 | $60.80 |
| Measured spread | $0.71 | $0.60 |
| Balance needed to risk 1% on 0.01 lot | $1,413 | $2,530 |

With $1,000 and a normal first-hour stop, the smallest lot risks about 1.4% in the Asian session and 2.5% in New York. Gold's range changes quickly, so rerun this on newer data before using it.

## 3. Long test, 2003 to 2026

Timeframe: daily prices, traded weekly, 2003 to 2026.

This test covers gold and seven currencies, with 2015 onwards held out. Positions can be long or short, are sized by risk, trade weekly one day after the signal, and pay overnight interest.

| Held out, after costs | Markets | Return a year | Volatility | Sharpe (95% interval) | Max drawdown |
|---|---|---|---|---|---|
| EWMA 50/200 | Gold | 1.3% | 18.7% | 0.07 (-0.46 to 0.62) | -57% |
| EWMA 50/200 | Gold and 7 currencies | -3.8% | 23.0% | -0.17 (-0.70 to 0.35) | -69% |
| Trend | Gold and 7 currencies | -5.3% | 17.8% | -0.30 (-0.84 to 0.20) | -63% |
| Trend | 7 currencies | -6.3% | 18.9% | -0.33 (-0.88 to 0.17) | -69% |
| Carry | 7 currencies | -1.2% | 9.7% | -0.13 (-0.68 to 0.47) | -37% |
| Always long | Gold | 10.3% | 18.7% | 0.55 (0.02 to 1.08) | -27% |

Returns are arithmetic averages in excess of cash. Every strategy's interval includes zero, so this does not prove that they must lose.

### EWMA crossover

![EWMA 50/200 and always long gold](results/ewma_growth.png)

![Sharpe ratio by pair, before and after 2015](results/ewma_grid.png)

On gold, 50/200 ranked first of 15 pairs before 2015 and 13th afterwards. The rank correlation between the two periods is -0.37. The pairs are similar to each other, so this is a warning rather than proof.

Going to cash instead of short did better (held-out Sharpe 0.38) but still trailed holding gold. With zero costs the held-out Sharpe is 0.11.

### Trend

![Trend and always long gold](results/growth.png)

The signal is the average direction of the past 1, 3 and 12 months. Its Sharpe was 0.35 from 2003 to 2014 and -0.30 afterwards, or -0.15 with zero costs. Most of the loss came from currencies: -0.33 for FX alone and 0.06 for gold alone. Five of six single lookbacks also lost money after 2015 ([chart](results/lookbacks.png)).

### Carry

![Trend and carry on currencies](results/carry_vs_trend.png)

The signal ranks eight currencies, including the dollar, by 3-month interest rate.

| Return a year | 2003 to 2014 | 2015 to 2026 |
|---|---|---|
| Interest | 4.6% | 4.0% |
| Price moves | -3.0% | -3.7% |
| Costs | -1.2% | -1.5% |
| Net | 0.4% | -1.2% |

The largest losses were in 2008, January 2015 (the Swiss franc unpegging) and March 2020 ([chart](results/carry_parts.png)). Other ways of building the signal, and removing each currency in turn, gave held-out Sharpe ratios from -0.33 to 0.07. The daily correlation with trend is 0.02.

## Method

- Rules were fixed before the first run of each strategy and not tuned afterwards. All variants tested are in `results/`.
- Tests replace future prices and check that earlier results do not change.
- Overnight interest is included in the long test. Gold is charged the dollar rate.
- Long-test costs are 1 to 2.5 basis points per trade plus 0.5% a year financing on position size. Position size uses a 60-day exponentially weighted volatility.
- The session test first used PAXG, a gold-backed token, and showed larger losses. Always buying and always selling should cancel with no costs, and on PAXG they did not, because thin trading was hitting stops. It was rerun with the same rules on Dukascopy spot gold, where they do.

## Limitations

- Trading costs are assumptions, not broker quotes. The spread in the session test was measured at Dukascopy.
- The strategies, and the weak years for trend and carry after 2008, were already well known, so the held-out period is not perfectly clean. Carry and the crossover were tested after the trend result had been seen.
- The 2021 to 2026 test uses gold futures prices in place of physical gold and leaves out storage and fund fees.
- The long test uses unadjusted front-month gold futures, with the dollar rate as an approximate roll cost.
- FX prices are Federal Reserve noon rates, which cannot be traded exactly.
- Prices inside a 15-minute bar are unknown. Stops fill at their price unless a bar opens beyond them.
- Euro and UK interest rates end in January 2026 and are carried forward. Ending the carry test in February 2026 gives a Sharpe of -0.19.
- Eight markets is a small sample.

## Running it

Python 3.13. Data is downloaded on the first run and needs no API key.

```
python -m venv .venv
.venv\Scripts\activate
pip install -r requirements.txt
pytest
python crossover.py
python sessions.py
python ewma.py
python study.py
python replay.py
```

| File | Purpose |
|---|---|
| `data.py` | Downloads and caches prices and interest rates |
| `backtest.py` | Signals, position sizing, costs and statistics |
| `crossover.py` | Section 1 |
| `sessions.py` | Section 2 |
| `ewma.py`, `study.py` | Section 3 |
| `replay.py` | Animation in section 1, takes about two minutes |
| `candles.py` | Candlestick drawing |

## Sources

[FRED](https://fred.stlouisfed.org) (Federal Reserve H.10, OECD), Yahoo Finance, [Dukascopy](https://www.dukascopy.com).

Moskowitz, Ooi and Pedersen, "Time Series Momentum" (2012). Koijen, Moskowitz, Pedersen and Vrugt, "Carry" (2018).

For research only, not investment advice.
