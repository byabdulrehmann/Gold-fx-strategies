# Do trend and carry work on gold and FX?

**Not in this test.** I tested two of the best-known strategies in currency markets, with realistic costs and a held-out period from 2015 to 2026. Neither showed evidence of an edge.

| Held-out, after costs | Markets | Return a year | Volatility | Sharpe (95% interval) | Max drawdown |
|---|---|---|---|---|---|
| Trend | Gold and 7 currencies | -5.3% | 17.8% | -0.30 (-0.84 to 0.20) | -63% |
| Trend | 7 currencies | -6.3% | 18.9% | -0.33 (-0.88 to 0.17) | -69% |
| Carry | 7 currencies | -1.2% | 9.7% | -0.13 (-0.68 to 0.47) | -37% |

Returns are arithmetic averages in excess of cash. Every interval includes zero, so this does not prove that the strategies must lose.

![Carry against trend](results/carry_vs_trend.png)

- **Carry lost less, but not because it was clearly better.** It ran at half the volatility, and the Sharpe intervals overlap almost completely.
- **The two are unrelated.** Their daily correlation is 0.02, which would make them useful together if either made money.

## Trend

A standard trend-following strategy had a Sharpe ratio of 0.35 from 2003 to 2014. In the held-out years it was -0.30 after costs, and still negative with no costs at all.

![Growth of $1](results/growth.png)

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

## Avoiding a fake result

- **Overnight interest is included.** Returns include the interest-rate gap between currencies. Gold is charged the dollar rate.
- **No look-ahead.** A test replaces future prices and checks that past results do not move. Letting each position earn the same day's return that its signal already used, a common bug, would have turned the held-out Sharpe from -0.30 into +0.65.
- **Every variant is reported.** See the CSV files in `results/`.

## Limitations

- The held-out period was not used for tuning, but it is not perfectly clean. Both strategies were already well known, and so were their weak years after 2008. Carry was also tested after the trend result had been seen.
- Trading costs are assumptions, not quotes from a broker.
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
python study.py
```

`data.py` loads data, `backtest.py` holds the rules and `study.py` produces the tables and charts.

Data: [FRED](https://fred.stlouisfed.org) (Federal Reserve H.10, OECD) and Yahoo Finance. The trend method follows Moskowitz, Ooi and Pedersen, "Time Series Momentum" (2012). The rank-based carry signal follows Koijen, Moskowitz, Pedersen and Vrugt, "Carry" (2018). For research only, not investment advice.
