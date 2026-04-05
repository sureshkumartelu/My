
import streamlit as st
import configparser
import os
import yfinance as yf
import numpy as np
from fetch_vix import fetch_nse_vix
from fetch_news_sentiment import fetch_news_sentiment
from fetch_market_regime import fetch_nifty_history, detect_market_regime

def get_vix_percentiles(config):
    try:
        vix_section = "VIX_DYNAMIC_THRESHOLDS"
        percentile_high = float(config.get(vix_section, "percentile_high", fallback=80))
        percentile_low = float(config.get(vix_section, "percentile_low", fallback=20))
        window_days = int(config.get(vix_section, "window_days", fallback=30))
        vix = yf.Ticker("^INDIAVIX")
        hist = vix.history(period=f"{window_days+5}d")
        if not hist.empty:
            vix_values = hist["Close"].dropna().values[-window_days:]
            vix_high = float(np.percentile(vix_values, percentile_high))
            vix_low = float(np.percentile(vix_values, percentile_low))
            return vix_high, vix_low, vix_values
    except Exception as e:
        st.error(f"Error fetching VIX percentiles: {e}")
    return 18, 13, []

def fetch_geo_political_risk(api_key):
    try:
        keywords = "India conflict OR war OR election OR crisis OR border OR protest OR terror OR strike OR violence"
        count = fetch_news_sentiment(api_key, query=keywords)
        if count is None:
            return "unknown"
        if count < 5:
            return "low"
        elif count < 15:
            return "medium"
        else:
            return "high"
    except Exception as e:
        st.error(f"Error fetching geo-political risk: {e}")
        return "unknown"

def suggest_strategy(vix, vix_high, vix_low, market_regime, geo_political_risk):
    if vix is None or market_regime == "unknown":
        return "Straddle"
    if geo_political_risk == "high":
        return "Iron Condor"
    if vix > vix_high:
        if market_regime.startswith("trending"):
            return "Strangle"
        else:
            return "Iron Fly"
    elif vix < vix_low:
        return "Covered Call"
    elif market_regime == "sideways":
        return "Iron Fly"
    elif market_regime == "volatile":
        return "Strangle"
    else:
        return "Straddle"

def main():
    st.title("FnO Strategy Suggester (Streamlit)")
    config = configparser.ConfigParser()
    config_path = os.path.join(os.path.dirname(__file__), 'a_config.ini')
    config.read(config_path)

    # VIX percentiles
    vix_high, vix_low, vix_values = get_vix_percentiles(config)
    st.write(f"VIX {len(vix_values)}d values: {vix_values}")
    st.write(f"High threshold: {vix_high:.2f}, Low threshold: {vix_low:.2f}")

    # User input or fetch for VIX
    vix = st.number_input("Today's VIX", value=float(vix_values[-1]) if len(vix_values) else 15.0)

    # News API key
    news_api_key = config.get("NEWS_API", "news_api_key", fallback=None)
    if not news_api_key:
        st.warning("News API key not found in config. Please add it under [NEWS_API] section.")
        news_sentiment = None
        geo_political_risk = "unknown"
    else:
        if st.button("Fetch News Sentiment"):
            news_sentiment = fetch_news_sentiment(news_api_key)
            st.write(f"News sentiment (article count): {news_sentiment}")
        else:
            news_sentiment = st.number_input("News Sentiment (article count)", min_value=0, value=10)
        if st.button("Fetch Geo-Political Risk"):
            geo_political_risk = fetch_geo_political_risk(news_api_key)
            st.write(f"Geo-political risk: {geo_political_risk}")
        else:
            geo_political_risk = st.selectbox("Geo-Political Risk", ["low", "medium", "high", "unknown"], index=0)

    # Market regime
    if st.button("Detect Market Regime"):
        df = fetch_nifty_history(days=20)
        market_regime = detect_market_regime(df)
        st.write(f"Detected market regime: {market_regime}")
    else:
        market_regime = st.selectbox("Market Regime", ["sideways", "trending_up", "trending_down", "volatile", "unknown"], index=0)

    # Suggest strategy
    strategy = suggest_strategy(vix, vix_high, vix_low, market_regime, geo_political_risk)
    st.success(f"Suggested Strategy: {strategy}")

if __name__ == "__main__":
    main()