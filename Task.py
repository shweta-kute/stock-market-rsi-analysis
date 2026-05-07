import yfinance as yf
import pandas as pd
import numpy as np

# Example list of Nifty 50 tickers (you can scrape or hard‑code)
tickers = ["RELIANCE.NS", "TCS.NS", "INFY.NS", "HDFCBANK.NS", "ICICIBANK.NS"]

data = {}
for ticker in tickers:
    df = yf.download(ticker, period="max", interval="1d")

    if df.empty:
        print(f"⚠️ Empty data for {ticker}")
        continue

    # If columns are multi‑index like ('Close','RELIANCE.NS'), flatten them
    if isinstance(df.columns, pd.MultiIndex):
        df.columns = df.columns.get_level_values(0)

    if not {"Open", "High", "Low", "Close", "Volume"}.issubset(df.columns):
        print(f"⚠️ Missing OHLC columns for {ticker}: {df.columns.tolist()}")
        continue

    df["Ticker"] = ticker
    data[ticker] = df

if not data:
    print("❌ No valid ticker data; stopping.")
    exit()

nifty = yf.download("^NSEI", period="max", interval="1d")
aths = {}

for ticker, df in data.items():
    df_close = df["Close"].dropna()
    all_time_high = df_close.max()
    dates_at_ath = df_close[df_close == all_time_high].index
    first_ath_date = dates_at_ath[0] if len(dates_at_ath) > 0 else None

    aths[ticker] = {
        "AllTimeHigh": all_time_high,
        "Date": first_ath_date,
        "DatesAtATH": dates_at_ath
    }

if aths:
    aths_df = pd.DataFrame(aths).T
    if {"AllTimeHigh", "Date"}.issubset(aths_df.columns):
        print(aths_df[["AllTimeHigh", "Date"]])
    else:
        print("Columns AllTimeHigh/Date not present in aths_df.")
else:
    print("No ATHs computed (no valid ticker data).")
weekly_data = {}
for ticker, df in data.items():
    weekly = df.resample("W-FRI").agg({
        "Open": "first",
        "High": "max",
        "Low": "min",
        "Close": "last",
        "Volume": "sum"
    }).dropna()
    weekly_data[ticker] = weekly

def find_swings(series, lookback=2):
    """
    Series = "Low" for swing lows, "High" for swing highs.
    lookback = how many weeks before/after must be compared.
    Returns: boolean mask where True = swing.
    """
    swing = [False] * len(series)
    values = series.values

    for i in range(lookback, len(series) - lookback):
        current = values[i]
        prevs = values[i - lookback : i]
        nexts = values[i + 1 : i + 1 + lookback]

        if (
            current <= np.min(prevs)   # lower than last N weeks
            and current <= np.min(nexts) # lower than next N weeks
        ):
            swing[i] = True

    return pd.Series(swing, index=series.index)

# Example for one ticker (weekly "Low")
for ticker, weekly_df in weekly_data.items():
    weekly_df["SwingLow"] = find_swings(weekly_df["Low"], lookback=2)
    weekly_df["SwingHigh"] = find_swings(weekly_df["High"], lookback=2)

def rsi(series, period=14):
    delta = series.diff()
    gain = (delta.where(delta > 0, 0)).rolling(period).mean()
    loss = (-delta.where(delta < 0, 0)).rolling(period).mean()
    rs = gain / loss
    rsi = 100 - (100 / (1 + rs))
    return rsi

for ticker, df in data.items():
    df["RSI"] = rsi(df["Close"], period=14)

from rsi_divergence import calculate_rsi, find_divergences

for ticker, df in data.items():
    close = df["Close"].dropna()
    rsi_series = calculate_rsi(close, period=14)
    divergences = find_divergences(
        prices=close,
        rsi=rsi_series,
        rsi_period=14,
        max_lag=3,
        include_hidden=True
    )

    if not isinstance(divergences, pd.DataFrame) or divergences.empty:
        print(f"{ticker} - No RSI divergences found.")
        continue

    # Use the real column name "kind"
    pos_div = divergences[divergences["kind"] == "regular_bullish"]
    neg_div = divergences[divergences["kind"] == "regular_bearish"]

    print(f"\n{ticker} - Positive RSI divergences (regular bullish):")
    if not pos_div.empty:
        print(pos_div[["p1_idx", "p1_price", "p2_idx", "p2_price", "r1_val", "r2_val"]])
    else:
        print("None.")

    print(f"\n{ticker} - Negative RSI divergences (regular bearish):")
    if not neg_div.empty:
        print(neg_div[["p1_idx", "p1_price", "p2_idx", "p2_price", "r1_val", "r2_val"]])
    else:
        print("None.")
class NiftyAnalytics:
    def __init__(self, tickers):
        self.tickers = tickers
        self.data = {}
        self.weekly = {}
        self.aths = {}
        self.divergences = {}

    def fetch_data(self, period="max"):
        for ticker in self.tickers:
            df = yf.download(ticker, period=period, interval="1d")
            if not df.empty:
                df["Ticker"] = ticker
                self.data[ticker] = df

    def compute_aths(self):
        for ticker, df in self.data.items():
            d = df["Close"].dropna()
            if len(d) > 0:
                ath = d.max()
                date = d[d == ath].index[0]
                self.aths[ticker] = {"Price": ath, "Date": date}

    def make_weekly(self):
        for ticker, df in self.data.items():
            weekly = df.resample("W-FRI").agg({
                "Open": "first",
                "High": "max",
                "Low": "min",
                "Close": "last",
                "Volume": "sum"
            }).dropna()
            weekly["SwingLow"] = find_swings(weekly["Low"], lookback=2)
            weekly["SwingHigh"] = find_swings(weekly["High"], lookback=2)
            self.weekly[ticker] = weekly

    # def compute_rsi_divergence(self):
    #     for ticker, df in self.data.items():
    #         close = df["Close"].dropna()
    #         df["RSI"] = calculate_rsi(close, period=14)
    #         rsi_ser = df["RSI"].dropna()
    #         divs = find_divergences(
    #             prices=close,
    #             rsi=rsi_ser,
    #             rsi_period=14,
    #             max_lag=3,
    #             include_hidden=True
    #         )
    #         self.divergences[ticker] = divs

if __name__ == "__main__":
    tickers = ["RELIANCE.NS", "TCS.NS", "INFY.NS", "HDFCBANK.NS", "ICICIBANK.NS"]
    # ... all the code blocks above already operate on `tickers` and `data`