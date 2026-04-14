import streamlit as st
import yfinance as yf
import pandas as pd
import plotly.express as px
import requests
import io

st.set_page_config(page_title="Magic Formula Stocks", layout="wide")

st.title("🪄 Magic Formula Stock Screener")
st.markdown("Find quality companies trading at good prices using Joel Greenblatt's Magic Formula")

@st.cache_data
def get_all_nse_tickers():
    """Fetches all active equity tickers from the NSE website."""
    url = "https://nsearchives.nseindia.com/content/equities/EQUITY_L.csv"
    headers = {
        'User-Agent': 'Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/91.0.4472.124 Safari/537.36'
    }
    
    try:
        response = requests.get(url, headers=headers, timeout=10)
        df = pd.read_csv(io.StringIO(response.text))
        tickers = df['SYMBOL'].astype(str) + '.NS'
        return tickers.tolist()
    except Exception as e:
        st.error(f"Failed to fetch NSE tickers: {e}")
        return []

# Sidebar for ticker input
st.sidebar.header("Configuration")

# Option to use NSE tickers or manual input
use_nse = st.sidebar.checkbox("📥 Fetch all NSE tickers", value=False)

if use_nse:
    if st.sidebar.button("🔄 Load NSE Tickers"):
        with st.spinner("Fetching NSE tickers..."):
            nse_tickers = get_all_nse_tickers()
        if nse_tickers:
            st.sidebar.success(f"✅ Loaded {len(nse_tickers)} NSE tickers")
            st.session_state.nse_tickers = nse_tickers
    
    # Use NSE tickers if available
    if 'nse_tickers' in st.session_state:
        tickers = st.session_state.nse_tickers
        st.sidebar.info(f"Using {len(tickers)} tickers from NSE")
        
        # Option to limit number of tickers to scan
        limit = st.sidebar.slider(
            "Limit tickers to scan (for faster results)",
            min_value=10,
            max_value=len(tickers),
            value=min(100, len(tickers)),
            step=10
        )
        tickers = tickers[:limit]
    else:
        st.sidebar.warning("Click 'Load NSE Tickers' to fetch from NSE")
        tickers = []
else:
    tickers_input = st.sidebar.text_area(
        "Enter tickers (one per line)",
        value="RELIANCE.NS\nTCS.NS\nINFY.NS\nHINDUNILVR.NS\nITC.NS\nMARUTI.NS\nASIANPAINT.NS\nHDFCBANK.NS\nNTPC.NS\nBAJFINANCE.NS\nSUNPHARMA.NS\nTITAN.NS",
        height=200
    )
    tickers = [t.strip() for t in tickers_input.split('\n') if t.strip()]

exclude_sectors_input = st.sidebar.multiselect(
    "Sectors to exclude",
    ["Financial Services", "Utilities", "Energy"],
    default=["Financial Services", "Utilities"]
)

def run_magic_formula(ticker_list, exclude_sectors):
    metrics = []
    progress_bar = st.progress(0)
    status_text = st.empty()
    
    for idx, symbol in enumerate(ticker_list):
        status_text.text(f"Fetching data for {symbol}...")
        try:
            stock = yf.Ticker(symbol)
            info = stock.info
            
            # Using standard proxies available in Yahoo Finance for reliability
            # ROC Proxy: Return on Assets (Higher is better)
            roc_proxy = info.get('returnOnAssets', 0) 
            
            # Earnings Yield Proxy: EV/EBITDA (Lower is better)
            ev_ebitda = info.get('enterpriseToEbitda', 0)
            
            # Grab the sector to filter out financials/utilities later
            sector = info.get('sector', 'Unknown')
            company_name = info.get('longName', symbol)
            
            # Filter out missing or negative data (meaning unprofitable companies)
            if roc_proxy and ev_ebitda and ev_ebitda > 0:
                metrics.append({
                    'Ticker': symbol,
                    'Company': company_name,
                    'ROC_Proxy': roc_proxy,
                    'EV_EBITDA': ev_ebitda,
                    'Sector': sector
                })
        except Exception as e:
            status_text.text(f"⚠️ Skipping {symbol}: {str(e)}")
        
        progress_bar.progress((idx + 1) / len(ticker_list))
    
    status_text.empty()
    progress_bar.empty()
    
    # Convert list of dictionaries to a Pandas DataFrame
    df = pd.DataFrame(metrics)
    
    if df.empty:
        return df

    # 1. Filter out Financials and Utilities
    df = df[~df['Sector'].isin(exclude_sectors)].copy()
    
    # 2. Rank for Quality (High ROC is better -> ascending=False)
    df['ROC_Rank'] = df['ROC_Proxy'].rank(ascending=False)
    
    # 3. Rank for Value (Low EV/EBITDA is better -> ascending=True)
    df['Value_Rank'] = df['EV_EBITDA'].rank(ascending=True)
    
    # 4. Calculate Magic Formula Score (Lower combined score is better)
    df['Magic_Score'] = df['ROC_Rank'] + df['Value_Rank']
    
    # 5. Sort by the final Magic Score to find the best stocks
    final_portfolio = df.sort_values('Magic_Score').reset_index(drop=True)
    
    return final_portfolio

if st.sidebar.button("🔍 Run Screener", use_container_width=True):
    st.session_state.results = run_magic_formula(tickers, exclude_sectors_input)
    st.session_state.run = True

if 'run' in st.session_state and st.session_state.run:
    results = st.session_state.results
    
    if results.empty:
        st.warning("No valid data fetched. Check your internet connection or ticker symbols.")
    else:
        # Key metrics
        col1, col2, col3, col4 = st.columns(4)
        col1.metric("Total Stocks Analyzed", len(results))
        col2.metric("Top Stock", results.iloc[0]['Ticker'])
        col3.metric("Magic Score (Top)", f"{results.iloc[0]['Magic_Score']:.1f}")
        col4.metric("Average ROC", f"{results['ROC_Proxy'].mean():.4f}")
        
        st.divider()
        
        # Results table
        st.subheader("📊 Top Magic Formula Stocks")
        display_df = results[['Ticker', 'Company', 'Sector', 'ROC_Proxy', 'EV_EBITDA', 'Magic_Score']].copy()
        display_df['ROC_Proxy'] = display_df['ROC_Proxy'].apply(lambda x: f"{x:.4f}")
        display_df['EV_EBITDA'] = display_df['EV_EBITDA'].apply(lambda x: f"{x:.2f}")
        display_df['Magic_Score'] = display_df['Magic_Score'].apply(lambda x: f"{x:.1f}")
        
        st.dataframe(display_df, use_container_width=True, hide_index=True)
        
        st.divider()
        
        # Visualizations
        col1, col2 = st.columns(2)
        
        with col1:
            st.subheader("Magic Score by Ticker")
            chart_data = results[['Ticker', 'Magic_Score']].sort_values('Magic_Score')
            fig = px.bar(chart_data, x='Ticker', y='Magic_Score', 
                        color='Magic_Score', color_continuous_scale='RdYlGn_r')
            st.plotly_chart(fig, use_container_width=True)
        
        with col2:
            st.subheader("ROC vs EV/EBITDA")
            fig = px.scatter(results, x='EV_EBITDA', y='ROC_Proxy', 
                           hover_data=['Ticker', 'Company'], 
                           size='Magic_Score', color='Magic_Score',
                           color_continuous_scale='RdYlGn_r')
            st.plotly_chart(fig, use_container_width=True)
        
        # Download results
        st.divider()
        csv = results.to_csv(index=False)
        st.download_button(
            label="📥 Download Results as CSV",
            data=csv,
            file_name="magic_formula_results.csv",
            mime="text/csv"
        )