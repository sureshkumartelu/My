import yfinance as yf
import pandas as pd
from datetime import datetime, timedelta

def fetch_nifty_history(days=20):
    """Fetch last N days of NIFTY index data from Yahoo Finance (symbol: ^NSEI)."""
    try:
        nifty = yf.Ticker("^NSEI")
        hist = nifty.history(period=f"{days+5}d")  # buffer for holidays
        if not hist.empty:
            hist = hist.tail(days)
            hist = hist.reset_index()
            hist = hist.rename(columns={"Close": "lastPrice", "Date": "timestamp"})
            return hist
    except Exception as e:
        print(f"Error fetching NIFTY history from Yahoo Finance: {e}")
    return None

def detect_market_regime(df):
    """Simple regime detection: trending, sideways, volatile."""
    if df is None or len(df) < 5:
        return "unknown"
    close = df['lastPrice'].astype(float)
    returns = close.pct_change().dropna()
    std = returns.std()
    trend = close.iloc[-1] - close.iloc[0]
    if std < 0.005:
        return "sideways"
    elif trend > 0 and std < 0.02:
        return "trending_up"
    elif trend < 0 and std < 0.02:
        return "trending_down"
    else:
        return "volatile"

if __name__ == "__main__":
    df = fetch_nifty_history(days=20)
    regime = detect_market_regime(df)
    print(f"Detected regime: {regime}")
