"""Download and align gold, FX and interest-rate data into daily excess returns.

FX spot: Federal Reserve H.10 noon rates (FRED). Rates: OECD 3-month interbank (FRED).
Gold: COMEX front-month futures (Yahoo Finance).
"""
import json
import time
from concurrent.futures import ThreadPoolExecutor
from io import StringIO
from pathlib import Path

import pandas as pd
import requests

CACHE = Path(__file__).parent / "data"
START, END = "2002-06-01", "2026-11-30"  # yen rates start in April 2002; END is fixed so results reproduce

# pair: (FRED series, True if FRED quotes it as foreign currency per dollar, rate country code)
FX = {
    "EUR": ("DEXUSEU", False, "EZ"),
    "GBP": ("DEXUSUK", False, "GB"),
    "AUD": ("DEXUSAL", False, "AU"),
    "NZD": ("DEXUSNZ", False, "NZ"),
    "JPY": ("DEXJPUS", True, "JP"),
    "CAD": ("DEXCAUS", True, "CA"),
    "CHF": ("DEXSZUS", True, "CH"),
}


def rate_id(country):
    return f"IR3TIB01{country}M156N"


def _get(url, **kw):
    r = requests.get(url, timeout=60, **kw)
    r.raise_for_status()
    return r


def fred(series):
    text = _get("https://fred.stlouisfed.org/graph/fredgraph.csv", params={"id": series}).text
    df = pd.read_csv(StringIO(text), index_col=0, parse_dates=True, na_values=".")
    return df.iloc[:, 0].rename(series).dropna()


def yahoo_bars(end=END):
    """Daily gold futures open, high, low and close."""
    # Yahoo rejects the default requests user agent
    r = _get(
        "https://query1.finance.yahoo.com/v8/finance/chart/GC=F",
        params={"period1": 946684800, "period2": int(pd.Timestamp(end).timestamp()) + 86400, "interval": "1d"},
        headers={"User-Agent": "Mozilla/5.0"},
    ).json()["chart"]["result"][0]
    idx = pd.to_datetime(r["timestamp"], unit="s", utc=True).tz_convert("America/New_York").tz_localize(None).normalize()
    q = r["indicators"]["quote"][0]
    df = pd.DataFrame({c: q[c.lower()] for c in ("Open", "High", "Low", "Close")}, index=idx).dropna(subset="Close")
    return df[~df.index.duplicated(keep="last")]


def yahoo_gold(end=END):
    return yahoo_bars(end)["Close"].rename("XAU")


def cached(name, fetch):
    path = CACHE / f"{name}.csv"
    if not path.exists():
        CACHE.mkdir(exist_ok=True)
        fetch().to_csv(path)
    return pd.read_csv(path, index_col=0, parse_dates=True).iloc[:, 0]


def cached_bars(name, fetch):
    """Open, high, low and close bars. Intraday ones are indexed by UTC start time."""
    path = CACHE / f"{name}.csv"
    if not path.exists():
        CACHE.mkdir(exist_ok=True)
        fetch().to_csv(path)
    return pd.read_csv(path, index_col=0, parse_dates=True)


def spot_15m(start="2020-12-01", end="2026-12-25"):
    """15-minute spot gold from Dukascopy: middle of the buy and sell prices, plus the spread."""
    first, last = (int(pd.Timestamp(t, tz="UTC").timestamp() * 1000) for t in (start, end))

    def page(side, t):
        for wait in (10, 30, 60, 120, 0):
            r = requests.get("https://freeserv.dukascopy.com/2.0/index.php", timeout=60, params={
                "path": "chart/json3", "splits": "true", "stocks": "true", "time_direction": "N", "jsonp": "_cb",
                "last_update": t, "offer_side": side, "instrument": "XAU/USD", "interval": "15MIN", "limit": 5000,
            }, headers={"User-Agent": "Mozilla/5.0", "Referer": "https://freeserv.dukascopy.com/"})
            if r.status_code != 429:  # 429 means slow down
                break
            time.sleep(wait)
        r.raise_for_status()
        return [row[:5] for row in json.loads(r.text[r.text.index("(") + 1:r.text.rindex(")")])]

    sides = {}
    for side in ("B", "A"):
        rows, t = [], first
        while t < last:
            new = [row for row in page(side, t) if not rows or row[0] > rows[-1][0]]
            if not new:
                break
            rows += new
            t = int(new[-1][0])
            time.sleep(1)
        df = pd.DataFrame(rows, columns=["Time", "Open", "High", "Low", "Close"]).astype(float)
        df.index = pd.to_datetime(df.pop("Time"), unit="ms", utc=True)
        sides[side] = df
    bid, ask = sides["B"].align(sides["A"], join="inner")
    df = ((bid + ask) / 2).assign(Spread=ask["Close"] - bid["Close"])
    return df[df.index < pd.Timestamp(end, tz="UTC")]


def futures_1h():
    """Hourly COMEX gold futures bars. Yahoo only keeps the last 730 days."""
    r = _get("https://query1.finance.yahoo.com/v8/finance/chart/GC=F", params={"range": "730d", "interval": "1h"},
             headers={"User-Agent": "Mozilla/5.0"}).json()["chart"]["result"][0]
    q = r["indicators"]["quote"][0]
    df = pd.DataFrame({c: q[c.lower()] for c in ("Open", "High", "Low", "Close")},
                      index=pd.to_datetime(r["timestamp"], unit="s", utc=True).rename("Time"))
    return df.dropna()


def load():
    """Return (spot, rates): dollars per unit of each asset, and annual rates in decimals."""
    jobs = {"XAU": yahoo_gold}
    for sid in [v[0] for v in FX.values()] + [rate_id(c) for c in ["US"] + [v[2] for v in FX.values()]]:
        jobs[sid] = lambda sid=sid: fred(sid)
    with ThreadPoolExecutor(8) as pool:
        raw = dict(zip(jobs, pool.map(lambda kv: cached(*kv), jobs.items())))

    spot = pd.DataFrame({k: 1 / raw[sid] if inverted else raw[sid] for k, (sid, inverted, _) in FX.items()})
    spot.insert(0, "XAU", raw["XAU"])
    spot = spot.dropna().loc[START:END]  # only days when every market has a price

    rates = pd.DataFrame({k: raw[rate_id(c)] for k, (_, _, c) in FX.items()})
    rates.insert(0, "XAU", 0.0)  # gold pays no interest
    rates["USD"] = raw[rate_id("US")]
    # A monthly average is only known once the month ends, so it applies from the next month.
    rates = (rates / 100).shift(1, freq="MS").ffill().reindex(spot.index, method="ffill")
    return spot, rates


def excess_returns(spot, rates):
    """Daily return of holding each asset funded in dollars: price move plus the interest gap."""
    years = spot.index.to_series().diff().dt.days / 365
    carry = rates[spot.columns].sub(rates["USD"], axis=0).shift(1).mul(years, axis=0)
    return (spot.pct_change() + carry).iloc[1:]
