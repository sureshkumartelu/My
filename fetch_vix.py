import yfinance as yf

def fetch_nse_vix():
    """Fetch the latest VIX value from Yahoo Finance (symbol: ^INDIAVIX)."""
    try:
        vix = yf.Ticker("^INDIAVIX")
        hist = vix.history(period="2d")
        if not hist.empty:
            return float(hist["Close"].iloc[-1])
    except Exception as e:
        print(f"Error fetching VIX from Yahoo Finance: {e}")
    return None

if __name__ == "__main__":
    vix = fetch_nse_vix()
    print(f"NSE VIX: {vix}")
