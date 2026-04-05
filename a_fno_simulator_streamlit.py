import streamlit as st
from kiteconnect import KiteConnect
import os
import configparser
import csv
from datetime import datetime

# Import your custom helper modules
from fetch_vix import fetch_nse_vix
from fetch_news_sentiment import fetch_news_sentiment
from fetch_market_regime import fetch_nifty_history, detect_market_regime

CSV_FILE = "fno_strategy_history.csv"
FIELDS = ["date", "day_of_week", "vix", "market_regime", "geo_political_risk", "news_sentiment", "chosen_strategy", "strategy_outcome", "notes"]

# --- 1. SETUP & CONFIG ---
st.set_page_config(page_title="FnO Strategy Logger", page_icon="📈")
st.title("📈 FnO Strategy Daily Logger")

config = configparser.ConfigParser(interpolation=None)
current_dir = os.path.dirname(os.path.abspath(__file__))
config_path = os.path.join(current_dir, "a_config.ini")
config.read(config_path)

api_key = config.get("ZERODHA", "api_key", fallback=None)
api_secret = config.get("ZERODHA", "api_secret", fallback=None)

if not api_key or not api_secret:
    st.error("Missing Zerodha API Key or Secret in config.")
    st.stop()

kite = KiteConnect(api_key=api_key)

# --- 2. CAPTURE LOGIN TOKEN FROM URL ---
# Streamlit catches the redirect from Zerodha here
if "request_token" in st.query_params:
    request_token = st.query_params["request_token"]
    try:
        data = kite.generate_session(request_token, api_secret=api_secret)
        # Save token to Streamlit's live memory
        st.session_state["access_token"] = data["access_token"]
        # Clear the web address
        st.query_params.clear()
        # Force the page to refresh instantly
        st.rerun() 
    except Exception as e:
        st.error(f"❌ Login failed: {e}")

# --- 3. THE GATEKEEPER (LOGGED OUT VIEW) ---
# If there is no token in memory, show the button and STOP the script
if "access_token" not in st.session_state:
    st.warning("You need to log in to Zerodha to fetch P&L data and run the logger.")
    login_url = kite.login_url()
    st.link_button("🔗 Click Here to Login to Kite", login_url)
    
    st.stop() # This is the magic command! Nothing below this line runs until you log in.

# ==========================================
# --- 4. MAIN DASHBOARD (LOGGED IN VIEW) ---
# ==========================================

# If the code makes it down here, it means you successfully logged in!
kite.set_access_token(st.session_state["access_token"])
st.success("🟢 Logged into Zerodha successfully!")

with st.spinner("Fetching market data..."):
    # 1. Fetch VIX
    vix = fetch_nse_vix()
    st.metric(label="India VIX", value=vix)

    # 2. Fetch News & Geo-Political Risk
    news_api_key = config.get("NEWS_API", "news_api_key", fallback=None)
    if not news_api_key:
        st.error("News API key not found in config.")
        st.stop()

    news_sentiment = fetch_news_sentiment(news_api_key)
    
    def fetch_geo_political_risk(key):
        count = fetch_news_sentiment(key, query="India conflict OR war OR election OR crisis OR border OR protest OR terror OR strike OR violence")
        if count is None: return "unknown"
        if count < 5: return "low"
        elif count < 15: return "medium"
        else: return "high"

    geo_political_risk = fetch_geo_political_risk(news_api_key)
    
    col1, col2 = st.columns(2)
    col1.metric("News Sentiment (Count)", news_sentiment)
    col2.metric("Geo-Political Risk", geo_political_risk.title())

    # 3. Fetch Market Regime
    df = fetch_nifty_history(days=20)
    market_regime = detect_market_regime(df)
    st.write(f"**Detected market regime:** {market_regime}")

    # 4. Suggest Strategy
    def suggest_strategy(v, mr, gpr):
        if v is None or mr == "unknown": return "Straddle"
        if gpr == "high": return "Iron Condor"
        if v > 18:
            return "Strangle" if mr.startswith("trending") else "Iron Fly"
        elif v < 13: return "Covered Call"
        elif mr == "sideways": return "Iron Fly"
        elif mr == "volatile": return "Strangle"
        else: return "Straddle"

    chosen_strategy = suggest_strategy(vix, market_regime, geo_political_risk)
    st.info(f"**Suggested Strategy:** {chosen_strategy}")

    # 5. Fetch P&L Outcome
    def fetch_strategy_outcome():
        try:
            positions = kite.positions()["day"]
            net_pnl = 0.0
            for pos in positions:
                tradingsym = pos.get("tradingsymbol", "")
                if "NIFTY" in tradingsym and ("CE" in tradingsym or "PE" in tradingsym):
                    pnl_value = pos.get("pnl")
                    if pnl_value is None:
                        pnl_value = (pos.get("realised", 0.0) or 0.0) + (pos.get("unrealised", 0.0) or 0.0)
                    net_pnl += float(pnl_value or 0.0)
            st.metric("Net NIFTY Options P&L", f"₹ {net_pnl:.2f}")
            return "profit" if net_pnl >= 0 else "loss"
        except Exception as e:
            st.error(f"Error fetching outcome: {e}")
            return "NA"

    strategy_outcome = fetch_strategy_outcome()

    # 6. Logging Button
    def log_strategy_entry(v, mr, gpr, ns, cs, so, n=""):
        today = datetime.now().strftime("%Y-%m-%d")
        day_of_week = datetime.now().strftime("%A")
        row = {"date": today, "day_of_week": day_of_week, "vix": v, "market_regime": mr, "geo_political_risk": gpr, "news_sentiment": ns, "chosen_strategy": cs, "strategy_outcome": so, "notes": n}
        
        file_exists = os.path.isfile(CSV_FILE)
        with open(CSV_FILE, mode="a", newline="") as file:
            writer = csv.DictWriter(file, fieldnames=FIELDS)
            if not file_exists: writer.writeheader()
            writer.writerow(row)

    st.divider()
    notes = st.text_input("Optional Daily Notes:")
    
    if st.button("Log Entry to CSV", type="primary"):
        log_strategy_entry(vix, market_regime, geo_political_risk, news_sentiment, chosen_strategy, strategy_outcome, notes)
        st.success("Successfully logged to CSV!")
