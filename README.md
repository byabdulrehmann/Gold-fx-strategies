# Does trend-following work on gold and FX?

**Not in this test.** A standard trend-following strategy on gold and seven major currencies had a Sharpe ratio of 0.35 from 2003 to 2014. On the held-out years, 2015 to 2026, it was -0.30 after costs, and still negative with no costs at all.

![Growth of $1](results/growth.png)

| After costs | Return a year | Volatility | Sharpe (95% interval) | Max drawdown |
|---|---|---|---|---|
| Trend, 2003 to 2014 | 6.6% | 18.7% | 0.35 (-0.19 to 0.87) | -35% |
| **Trend, held-out 2015 to 2026** | **-5.3%** | **17.8%** | **-0.30 (-0.84 to 0.20)** | **-63%** |
| Always long gold, held-out | 10.3% | 18.7% | 0.55 (0.02 to 1.08) | -27% |

Returns are arithmetic averages in excess of cash. The trend intervals all include zero, so the data shows no evidence of an edge. It does not prove that the strategy must lose.

## The strategy

All parameters were fixed before the first performance run and were not changed afterwards.

1. **Signal:** average the direction of the past 1, 3 and 12 months of excess returns.
2. **Size:** give each market equal risk, using a 60-day exponentially weighted volatility estimate.
3. **Trade:** rebalance weekly, one trading day after the signal.
4. **Costs:** 1 to 2.5 basis points per trade, plus 0.5% a year financing markup on position size.

## What I found

- **Costs are not the main problem.** The held-out Sharpe is -0.15 with zero costs.
- **The lookback is not the main problem.** Five of six single lookbacks lost money after 2015, and the sixth made roughly nothing.
- **Currencies did the damage.** Held-out Sharpe was -0.33 for FX alone and 0.06 for gold alone.
- **It did not beat simply holding gold.** Alpha against long gold was -1.1% a year (t = -0.3) over the full period. Gold is a flattering benchmark, because we already know it rose.

![Lookback robustness](results/lookbacks.png)

## Avoiding a fake result

- **Overnight interest is included.** Returns include the interest-rate gap between currencies. Gold is charged the dollar rate.
- **No look-ahead.** A test replaces future prices and checks that past results do not move. Letting each position earn the same day's return that its signal already used, a common bug, would have turned the held-out Sharpe from -0.30 into +0.65.
- **Every variant is reported.** See the CSV files in `results/`.

## Limitations

- The held-out period was not used for tuning, but it is not perfectly clean. Trend-following was already well known, and so was its weak decade after 2009.
- Trading costs are assumptions, not quotes from a broker.
- FX prices are Federal Reserve noon rates, which cannot be traded exactly.
- Gold uses unadjusted front-month futures. Subtracting the dollar interest rate approximates the cost of rolling contracts.
- Euro and UK interest-rate series end in January 2026, so the last value is carried forward.
- Eight markets is few. Professional trend funds trade many more, including bonds, equities and commodities.

## Run it

Needs Python 3.13. The first run downloads the data, with no API key.

```
python -m venv .venv
.venv\Scripts\activate
pip install -r requirements.txt
pytest
python study.py
```

`data.py` loads data, `backtest.py` holds the rules and `study.py` produces every number and chart here.

Data: [FRED](https://fred.stlouisfed.org) (Federal Reserve H.10, OECD) and Yahoo Finance. The method follows Moskowitz, Ooi and Pedersen, "Time Series Momentum" (2012). For research only, not investment advice.
