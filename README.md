# EWMA crossover backtest on gold

**Can a simple moving-average rule beat just holding gold? From January 2021 to December 2026, no.** The crossover turned $1,000 into $1,431, while buy and hold turned it into $1,924.

![Replay of the crossover trading gold from 2021 to 2026](results/replay.gif)

The replay shows only what was known on each date: gold, both averages, every buy and sell, and both $1,000 accounts. The full picture:

![Crossover against buy and hold](results/crossover_report.png)

Every chart here uses candlesticks. Green closed at or above its open, red closed below it, and the thin wicks show the highest and lowest point in between. Balance candles open where the previous one closed.

| January 2021 to 24 December 2026 | Crossover | Buy and hold |
|---|---|---|
| Total return | 43% | 92% |
| Return a year | 6.2% | 11.6% |
| Volatility | 16.9% | 19.0% |
| Sharpe (95% interval) | 0.44 (-0.29 to 1.17) | 0.67 (-0.05 to 1.39) |
| Max drawdown | -34% | -34% |
| Time holding gold | 77% | 100% |

## The rule

An exponentially weighted moving average (EWMA) is an average price that gives recent days more weight.

1. **Buy** when the 50-day EWMA crosses above the 200-day EWMA.
2. **Sell** and hold cash when it drops back under.
3. **Shift every signal by one day**, so each day's position uses only the previous close.
4. **Pay** 2 basis points on every buy and sell. Cash earns nothing.

## Why it lost

- **Sideways markets hurt it.** In 2021 and 2022 gold went nowhere, and the rule kept buying after rises and selling after falls. All four of its holding periods from those years lost money.
- **One trade made all the profit.** Of seven holding periods, the one from October 2023 to July 2026 returned 106%. The other six together lost money.
- **It did not reduce the worst loss.** It was still holding gold through most of the 2026 fall, so its drawdown matched buy and hold.

Results move with small timing changes. Shifting signals by two days instead of one gives 52%, and paying interest on idle cash gives 48%. Both still trail buy and hold.

50/200 was the worst of 15 pairs in this period, and five pairs beat buy and hold. That is only known in hindsight, which leads to the next question.

# Day trading gold with $1,000

**Can simple rules day trade gold from a $1,000 account? Not in the Asian session, where every rule lost about 90%. In New York the best one broke even over six years, while buying gold and waiting made $924.**

![What $1,000 became in each session](results/sessions.png)

| January 2021 to 24 December 2026, after costs | $1,000 became | Win rate | Worst fall | Longest losing run | Trades the account could take |
|---|---|---|---|---|---|
| Asian, breakout | $115 | 32% | -89% | 18 | 50% |
| Asian, crossover | $99 | 28% | -92% | 23 | 38% |
| Asian, always buy | $91 | 28% | -91% | 20 | 35% |
| New York, breakout | $1,018 | 44% | -30% | 10 | 75% |
| New York, crossover | $387 | 40% | -63% | 9 | 53% |
| New York, always buy | $304 | 40% | -70% | 12 | 46% |
| Buy gold and wait | $1,924 | | -34% | | |

Flat lines in the chart are accounts that had shrunk too far to open even the smallest trade.

The New York breakout result is partly luck. $1,000 was often too small for a trade, so the account skipped a quarter of them. Taking every trade at the same 1% risk would have left $662.

## Session rules

Committed before the first run. Each session is tested with its own $1,000.

- **Hours:** Asian is 08:00 to 16:00 in Tokyo, New York is 08:00 to 16:00 in New York. Every trade closes by the end of its session, and there is at most one a day.
- **Breakout:** after the first hour, follow the first 15-minute close outside that hour's range. The stop goes on the other side of the range.
- **Crossover:** after the first hour, buy if the 50-bar EWMA is above the 200-bar one, otherwise sell short. The stop is one first-hour range away.
- **Always buy:** the same as the crossover but always long, as a benchmark.
- **Size:** risk 1% of the balance, in steps of 0.01 lot (one ounce). If that is too small for one ounce, take one ounce only if it risks 2% or less, otherwise skip. Leverage is capped at 20.
- **Costs:** 2 basis points on entry and on exit, for spread and slippage.

### What a trade looks like

![The latest breakout trade in each session](results/sessions_trades.png)

These are the latest breakout trades in the data, not picked for how they turned out.

## Why the sessions differ

**Costs decide the Asian session.** For most of these years gold moved only about 0.11% in the first Asian hour, so stops were tight, and a round trip costs 0.04%. Before costs, all three Asian rules earned roughly nothing.

| Average result per trade, risking 1% | No costs | 1 bp a side | 2 bps a side | 4 bps a side |
|---|---|---|---|---|
| Asian, breakout | 0.00% | -0.12% | -0.24% | -0.49% |
| Asian, crossover | 0.06% | -0.10% | -0.25% | -0.57% |
| New York, breakout | 0.06% | 0.02% | -0.02% | -0.11% |
| New York, crossover | 0.05% | 0.00% | -0.04% | -0.14% |

Half the measured spread was about 1 basis point, so the 1 bp column is close to paying the spread with no slippage. Even there, no rule shows a reliable edge: the best is the New York breakout, with a t-statistic of 0.6 where about 2 is the usual minimum.

## Going into 2027

A normal session in 2026, per ounce, which is 0.01 lot:

| Median | Asian | New York |
|---|---|---|
| First-hour range | $14.13 | $25.30 |
| Whole-session range | $53.88 | $60.80 |
| Measured spread | $0.71 | $0.60 |
| Balance needed to risk 1% on 0.01 lot | $1,413 | $2,530 |

- **$1,000 is small for gold now.** With a normal first-hour stop, the smallest lot risks about 1.4% in the Asian session and 2.5% in New York.
- **Compare the stop with the cost.** The tighter the stop, the more of each trade goes to the spread.
- **Expect long losing runs.** The New York rules lost 9 to 12 times in a row, and the Asian ones 18 to 23.
- **Compare with doing nothing.** Buying gold once beat all six tests.

These figures describe 2026. Gold's range can change quickly, so rerun them on newer data.

## A price source that gave a false result

The first run used PAXG, a gold-backed token, and showed even larger losses. A check caught it: with no costs, always buying and always selling should cancel out, but both lost. From 2021 to 2024 the token's thin trading made its price jitter enough to hit stops. The test was rerun with the same rules on Dukascopy spot gold, where they cancel to about zero.

# Stress test: does it hold up over 23 years?

Seven trades are too few to judge a rule. The rest of this project tests the crossover from 2003 to 2026, holds back 2015 onwards, and compares it with two other well-known strategies, trend and carry.

**On gold, 50/200 was the best of 15 pairs before 2015, then ranked 13th of 15 afterwards.** No strategy showed reliable evidence of an edge in the held-out years.

This version is stricter than the one above. It also bets against falling markets, sizes positions by risk, waits an extra day to trade and pays overnight interest.

| Held-out, after costs | Markets | Return a year | Volatility | Sharpe (95% interval) | Max drawdown |
|---|---|---|---|---|---|
| EWMA 50/200 | Gold | 1.3% | 18.7% | 0.07 (-0.46 to 0.62) | -57% |
| EWMA 50/200 | Gold and 7 currencies | -3.8% | 23.0% | -0.17 (-0.70 to 0.35) | -69% |
| Trend | Gold and 7 currencies | -5.3% | 17.8% | -0.30 (-0.84 to 0.20) | -63% |
| Trend | 7 currencies | -6.3% | 18.9% | -0.33 (-0.88 to 0.17) | -69% |
| Carry | 7 currencies | -1.2% | 9.7% | -0.13 (-0.68 to 0.47) | -37% |

Returns are arithmetic averages in excess of cash. Every interval includes zero, so this does not prove that the strategies must lose.

## EWMA crossover, long and short

![The crossover on gold](results/ewma_signal.png)

### Rules

The 50/200 pair was committed to this repository before the first run.

1. **Signal:** buy while the 50-day EWMA is above the 200-day EWMA, and sell short while it is below.
2. **Size, timing and costs:** the same as for the other strategies, listed under [Trend](#trend).

### What I found

![Growth of the crossover](results/ewma_growth.png)

| Gold, after costs | 2003 to 2014 Sharpe | 2015 to 2026 Sharpe |
|---|---|---|
| EWMA 50/200, long or short | 0.68 | 0.07 |
| EWMA 50/200, long or flat | 0.75 | 0.39 |
| Always long gold | 0.58 | 0.55 |

- **It did not beat holding gold.** Its held-out alpha against always holding gold was -3.0% a year (t = -0.6).
- **Shorting gold hurt.** Moving to cash instead of going short did better, but still trailed holding gold in the held-out years.
- **Costs are not the reason.** There were only 31 crossovers in 23 years. With zero costs the held-out Sharpe is 0.11.

### Does the best pair keep winning?

![Every pair, before and after 2015](results/ewma_grid.png)

No. Pairs that did well before 2015 tended to do worse afterwards: the rank correlation between the two periods is -0.37 on gold and -0.56 across all eight markets. The pairs are similar to each other, so treat this as a warning rather than proof. On gold, choosing the best backtest would have picked one of the weakest pairs for the next 12 years. Across all eight markets, every pair lost money after 2015.

## Trend

A standard trend-following strategy had a Sharpe ratio of 0.35 from 2003 to 2014. In the held-out years it was -0.30 after costs, and still negative with no costs at all.

![Growth of $1,000](results/growth.png)

| After costs | Return a year | Volatility | Sharpe (95% interval) | Max drawdown |
|---|---|---|---|---|
| Trend, 2003 to 2014 | 6.6% | 18.7% | 0.35 (-0.19 to 0.87) | -35% |
| **Trend, held-out 2015 to 2026** | **-5.3%** | **17.8%** | **-0.30 (-0.84 to 0.20)** | **-63%** |
| Always long gold, held-out | 10.3% | 18.7% | 0.55 (0.02 to 1.08) | -27% |

### Rules

All parameters were fixed before the first performance run and were not changed afterwards.

1. **Signal:** average the direction of the past 1, 3 and 12 months of excess returns.
2. **Size:** give each market equal risk, using a 60-day exponentially weighted volatility estimate.
3. **Trade:** rebalance weekly, one trading day after the signal.
4. **Costs:** 1 to 2.5 basis points per trade, plus 0.5% a year financing markup on position size.

### What I found

- **Costs are not the main problem.** The held-out Sharpe is -0.15 with zero costs.
- **The lookback is not the main problem.** Five of six single lookbacks lost money after 2015, and the sixth made roughly nothing.
- **Currencies did the damage.** Held-out Sharpe was -0.33 for FX alone and 0.06 for gold alone.
- **It did not beat simply holding gold.** Alpha against long gold was -1.1% a year (t = -0.3) over the full period. Gold is a flattering benchmark, because we already know it rose.

![Lookback robustness](results/lookbacks.png)

## Carry

Carry holds currencies with high interest rates against currencies with low ones. It profits if exchange rates do not move enough to cancel the interest.

### Rules

The rules were committed to this repository before the first run.

1. **Signal:** rank eight currencies, including the dollar, by 3-month interest rate. The highest scores +1 and the lowest -1.
2. **Size, timing and costs:** identical to trend.
3. **Markets:** currencies only, because gold pays no interest.

### What I found

![Where carry returns came from](results/carry_parts.png)

| Return a year | 2003 to 2014 | 2015 to 2026 |
|---|---|---|
| Interest earned | 4.6% | 4.0% |
| Price moves | -3.0% | -3.7% |
| Costs | -1.2% | -1.5% |
| **Net** | **0.4%** | **-1.2%** |

- **The interest was real, but prices took most of it back.** Costs then removed what was left. With zero costs the held-out Sharpe is 0.02.
- **Losses came in sudden drops.** The largest were in 2008, January 2015, when the Swiss franc was unpegged, and March 2020.
- **No variant rescues it.** Across two other ways of building the signal, and removing each currency in turn, the held-out Sharpe ranged from -0.33 to 0.07.

## Carry against trend

![Carry against trend](results/carry_vs_trend.png)

- **Carry lost less, but not because it was clearly better.** It ran at half the volatility, and the Sharpe intervals overlap almost completely.
- **The two are unrelated.** Their daily correlation is 0.02, which would make them useful together if either made money.

## Avoiding a fake result

- **Overnight interest is included.** Returns include the interest-rate gap between currencies. Gold is charged the dollar rate.
- **No look-ahead.** A test replaces future prices and checks that past results do not move. Letting each position earn the same day's return that its signal already used, a common bug, would have turned the held-out Sharpe from -0.30 into +0.65.
- **Every variant is reported.** See the CSV files in `results/`.

## Limitations

- The held-out period was not used for tuning, but it is not perfectly clean. All three strategies were already well known, and so were the weak years for trend and carry after 2008. Carry and the crossover were also tested after the trend result had been seen.
- The 2021 to 2026 backtest uses gold futures prices as a stand-in for owning gold, and leaves out storage or fund fees. Data runs to 24 December 2026.
- Trading costs are assumptions, not quotes from a broker. In the session test the spread is measured, but at Dukascopy, and other brokers may charge more.
- The session test cannot see the order of prices inside a 15-minute bar. It assumes stops fill at their price unless a bar opens beyond them. It tests three simple rules, not every way to day trade.
- FX prices are Federal Reserve noon rates, which cannot be traded exactly.
- Gold uses unadjusted front-month futures. Subtracting the dollar interest rate approximates the cost of rolling contracts.
- Euro and UK interest-rate series end in January 2026, so the last value is carried forward. Ending the carry test in February 2026 gives a similar result (Sharpe -0.19).
- Eight markets is few. Professional trend funds trade many more, including bonds, equities and commodities.

## Run it

Needs Python 3.13. The first run downloads the data, with no API key.

```
python -m venv .venv
.venv\Scripts\activate
pip install -r requirements.txt
pytest
python crossover.py   # prints the result and opens the chart
python replay.py      # redraws the animation, takes a couple of minutes
python sessions.py    # day trading with $1,000; the first download takes a few minutes
python ewma.py
python study.py
```

`data.py` loads data, `backtest.py` holds the rules, `candles.py` draws the candlesticks, `crossover.py` runs the 2021 to 2026 backtest, `replay.py` animates it, `sessions.py` runs the day trading test, `ewma.py` runs the 23-year crossover test and `study.py` runs trend and carry.

Data: [FRED](https://fred.stlouisfed.org) (Federal Reserve H.10, OECD), Yahoo Finance and [Dukascopy](https://www.dukascopy.com) (15-minute spot gold). The trend method follows Moskowitz, Ooi and Pedersen, "Time Series Momentum" (2012). The rank-based carry signal follows Koijen, Moskowitz, Pedersen and Vrugt, "Carry" (2018). For research only, not investment advice.
