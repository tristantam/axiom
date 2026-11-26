from functools import partial

import streamlit as st
import yfinance as yf
import pandas as pd

import plotly.graph_objects as go

from exposure import render_exposure
from portfolio_currency import load_converted_prices
from stock_research import render_stock_comparison, render_stock_research

from analysis_tools import (
    render_allocation_lab,
    render_comparison,
    render_risk_lab,
    render_scenario_explorer,
)

st.set_page_config(
    page_title="Axiom | Portfolio Intelligence",
    page_icon="◈",
    layout="wide",
    initial_sidebar_state="collapsed"
)

# Website styling

st.markdown("""
<style>
    @import url('https://fonts.googleapis.com/css2?family=DM+Sans:wght@400;500;600;700&family=IBM+Plex+Mono:wght@400;500&display=swap');

    /* Main website */
    .stApp {
        background: #0E0F11;
        color: #F4F4F5;
    }

    .block-container {
        max-width: 1180px;
        padding-top: 3.5rem;
        padding-bottom: 4rem;
    }

    /* Typography */
    html, body, [class*="css"], p,
    h1, h2, h3, label, input, button {
        font-family: 'DM Sans', -apple-system,
                     BlinkMacSystemFont, sans-serif !important;
    }

    h1 {
        font-size: clamp(3rem, 5vw, 5rem) !important;
        font-weight: 600 !important;
        letter-spacing: -0.065em !important;
        line-height: 1.05 !important;
        color: #F4F4F5 !important;
    }

    h2, h3 {
        color: #F4F4F5 !important;
        letter-spacing: -0.045em !important;
        font-weight: 600 !important;
    }

    p, label {
        color: #B0B0B5;
    }

    /* Technical labels */
    [data-testid="stCaptionContainer"] {
        color: #929298 !important;
        font-family: 'IBM Plex Mono', monospace !important;
        font-size: 0.76rem !important;
        letter-spacing: 0.025em;
    }

    .axiom-header {
        display: flex;
        flex-wrap: wrap;
        align-items: center;
        justify-content: space-between;
        gap: 1rem 2rem;
        border-bottom: 1px solid #303136;
        padding-bottom: 1.25rem;
        margin-bottom: clamp(1.5rem, 4vw, 3.5rem);
    }

    .axiom-header a {
        color: #B0B0B5;
        text-decoration: none;
    }

    .axiom-header a:hover,
    .axiom-header a:focus-visible {
        color: #FF805F;
    }

    .axiom-header a:focus-visible {
        outline: 2px solid #FF805F;
        outline-offset: 4px;
    }

    .axiom-header .axiom-brand {
        color: #F4F4F5;
        font-family: 'DM Sans', sans-serif;
        font-size: 1.5rem;
        font-weight: 700;
        letter-spacing: -0.04em;
    }

    .axiom-brand span {
        color: #FF633E;
    }

    .axiom-header nav {
        display: flex;
        flex-wrap: wrap;
        gap: 0.75rem 1.5rem;
        font-family: 'IBM Plex Mono', monospace;
        font-size: 0.8rem;
    }

    :is(#overview, #portfolio-builder, #risk-overview, #portfolio-performance,
        #portfolio-drawdown, #portfolio-allocation, #compare-portfolios, #risk-lab, #allocation-lab, #scenario-explorer, #stock-research, #portfolio-exposure, #compare-stocks) {
        scroll-margin-top: 4rem;
    }

    .st-key-risk_metrics [data-testid="stHorizontalBlock"] {
        display: grid;
        grid-template-columns: repeat(auto-fit, minmax(min(100%, 190px), 1fr));
    }

    .st-key-risk_metrics [data-testid="stColumn"] {
        width: 100%;
        min-width: 0;
    }

    .st-key-risk_metrics [data-testid="stMetricLabel"] p {
        white-space: normal;
        overflow-wrap: anywhere;
    }

    /* Metric cards */
    [data-testid="stMetric"] {
        background: #191A1E;
        border: 1px solid #303136;
        border-radius: 14px;
        padding: 24px;
    }

    [data-testid="stMetricLabel"] {
        color: #A1A1AA !important;
    }

    [data-testid="stMetricValue"] {
        color: #FAFAFA !important;
        font-size: 2rem !important;
        font-weight: 600 !important;
        letter-spacing: -0.045em;
    }

    /* Portfolio inputs */
    [data-testid="stTextInput"] input {
        background: #1B1C20 !important;
        color: #FFFFFF !important;
        border-radius: 8px !important;
    }

    [data-testid="stSelectbox"] > div > div {
        background: #1B1C20 !important;
        color: #FFFFFF !important;
        border-radius: 8px !important;
    }

    /* Accent */
    [data-testid="stSlider"] [role="slider"] {
        background: #FF633E !important;
    }

    /* Separators */
    hr {
        border-color: #303136 !important;
    }

    /* Remove default Streamlit decoration */
    #MainMenu, footer {
        visibility: hidden;
    }

    header[data-testid="stHeader"] {
        background: #0E0F11;
    }
</style>
""", unsafe_allow_html=True)



# Download stock data
@st.cache_data(ttl=900)
def load_market_prices(tickers, period, *, start=None, end=None):
    date_options = {"period": period}
    if start is not None and end is not None:
        # Yahoo's end date is exclusive.
        date_options = {"start": start, "end": (pd.Timestamp(end) + pd.Timedelta(days=1)).date().isoformat()}
    data = yf.download(
        list(tickers),
        auto_adjust=True,
        progress=False,
        **date_options
    )
    if data.empty:
        raise ValueError("No market data was returned.")

    prices = data["Close"]
    if isinstance(prices, pd.Series):
        prices = prices.to_frame()

    prices = prices.reindex(columns=list(tickers))
    missing_tickers = prices.columns[prices.isna().all()]
    if len(missing_tickers):
        symbols = ", ".join(missing_tickers)
        raise ValueError(
            f"No price data for {symbols}. Check the ticker or try a different period."
        )

    prices = prices.dropna()
    if len(prices) < 3:
        raise ValueError("Not enough shared price history.")
    return prices


# Branding
st.markdown("""
<header class="axiom-header">
    <a class="axiom-brand" href="#overview"><span aria-hidden="true">◈</span> AXIOM</a>
    <nav aria-label="Portfolio dashboard">
        <a href="#stock-research">Research</a>
        <a href="#compare-stocks">Compare Stocks</a>
        <a href="#portfolio-builder">Builder</a>
        <a href="#risk-overview">Risk</a>
        <a href="#portfolio-performance">Performance</a>
        <a href="#portfolio-drawdown">Drawdown</a>
        <a href="#portfolio-allocation">Holdings</a>
        <a href="#portfolio-exposure">Exposure</a>
        <a href="#compare-portfolios">Compare</a>
        <a href="#risk-lab">Risk Lab</a>
        <a href="#allocation-lab">Allocation Lab</a>
        <a href="#scenario-explorer">Scenarios</a>
    </nav>
</header>
""", unsafe_allow_html=True)

st.title("Intelligence behind every investment.", anchor="overview")
st.write(
    "Analyze performance. Quantify risk. "
    "Build your portfolio with clarity."
)


st.divider()

base_currency = st.selectbox("Analysis currency", ["USD", "CAD", "EUR", "GBP", "JPY", "AUD", "CHF"])
load_data = partial(load_converted_prices, base_currency=base_currency, load_prices=load_market_prices)
render_stock_research()
render_stock_comparison(load_data, base_currency)

# Portfolio controls
st.subheader("Portfolio Builder", anchor="portfolio-builder")

ticker_options = (
    "AAPL", "MSFT", "AMZN", "GOOGL", "META", "NVDA", "TSLA",
    "AMD", "JPM", "V", "SHOP.TO", "RY.TO", "7203.T", "ASML.AS", "SPY", "QQQ",
)


@st.cache_data(ttl=900)
def search_stocks(query):
    matches = {}
    for quote in yf.Search(query, max_results=12, news_count=0).quotes:
        symbol = quote.get("symbol")
        if not symbol or quote.get("quoteType") not in {"EQUITY", "ETF"}:
            continue
        name = quote.get("longname") or quote.get("shortname")
        exchange = quote.get("exchDisp") or quote.get("exchange")
        matches[symbol] = " · ".join(filter(None, (symbol, name, exchange, quote.get("currency"))))
    return matches


with st.expander("Find a stock by company name"):
    with st.form("company_search"):
        company = st.text_input("Company name or ticker", placeholder="Toyota or Shopify").strip()
        submitted = st.form_submit_button("Search listings")
    if submitted:
        try:
            st.session_state.company_matches = search_stocks(company) if company else {}
        except Exception:
            st.session_state.company_matches = {}
            st.warning("Company search is unavailable. You can still enter a ticker directly.")
        else:
            if not st.session_state.company_matches:
                st.info("No matching listings. Try another company name or enter the ticker directly.")
    if st.session_state.get("company_matches"):
        st.caption("Matching listings are now in the stock dropdowns below.")


def select_ticker(label, *, key, index=None):
    matches = st.session_state.get("company_matches", {})
    current = st.session_state.get(key)
    options = tuple(dict.fromkeys((*ticker_options, *matches, *([current] if current else []))))
    selected_index = options.index(current) if current else index
    ticker = st.selectbox(
        label, options, index=selected_index, key=key, accept_new_options=True,
        format_func=lambda symbol: matches.get(symbol, symbol),
        placeholder="Search or enter a ticker",
    )
    return (ticker or "").strip().upper()


col1, col2, col3 = st.columns(3)

with col1:
    stock1 = select_ticker("First stock", key="stock_1", index=0)

with col2:
    stock2 = select_ticker("Second stock", key="stock_2", index=1)

with col3:
    period = st.selectbox(
        "Historical period",
        ["6mo", "1y", "2y", "5y"],
        index=1
    )

st.caption("Type a Yahoo Finance symbol and press Enter to add it.")

st.caption("Portfolio and benchmark returns include historical currency conversion. Stock Research shows the original quote currency.")


holding_count = st.number_input(
    "Number of holdings", min_value=2, max_value=10, value=2, step=1,
)
tickers = [stock1, stock2]
for slot in range(3, holding_count + 1):
    tickers.append(select_ticker(f"Stock {slot}", key=f"stock_{slot}"))

weight1 = st.slider(
    "Allocation to first stock (%)",
    min_value=0,
    max_value=100,
    value=60,
    key="portfolio_weight",
)

starting_weights = [weight1]
for slot in range(2, holding_count):
    starting_weights.append(st.number_input(
        f"Allocation to stock {slot} (%)",
        min_value=0,
        max_value=100,
        value=0,
        step=1,
        key=f"weight_{slot}",
    ))

remaining_weight = 100 - sum(starting_weights)
if remaining_weight < 0:
    st.error(f"Starting weights exceed 100% by {-remaining_weight} percentage points.")
    st.stop()

starting_weights.append(remaining_weight)
st.caption(" · ".join(
    f"{ticker or f'Stock {slot}'} {weight}%"
    for slot, (ticker, weight) in enumerate(zip(tickers, starting_weights), start=1)
))
if "" in tickers or len(set(tickers)) != len(tickers):
    st.error("Enter a different ticker for each holding.")
    st.stop()

# Calculate live portfolio analytics
try:
    prices = load_data(tuple(tickers), period)
except Exception as error:
    st.error(f"Unable to load stock data: {error}")
    st.stop()

normalized = prices / prices.iloc[0] * 100
weights = pd.Series(starting_weights, index=tickers)
position_values = normalized.mul(weights / 100)
portfolio = position_values.sum(axis=1)

portfolio_returns = portfolio.pct_change(fill_method=None).dropna()
stock_returns = prices.pct_change(fill_method=None).dropna()

total_return = (portfolio.iloc[-1] / portfolio.iloc[0] - 1) * 100

volatility = portfolio_returns.std() * (252 ** 0.5) * 100

running_peak = portfolio.cummax()
drawdown = (portfolio / running_peak - 1) * 100
max_drawdown = drawdown.min()

correlations = stock_returns.corr()
pair_correlations = [
    correlations.iloc[i, j]
    for i in range(len(tickers))
    for j in range(i)
]
correlation = pd.Series(pair_correlations).mean()


# Annualized Sharpe Ratio
risk_free_rate = 0.03

annualized_return = (
    (portfolio.iloc[-1] / portfolio.iloc[0])
    ** (252 / len(portfolio_returns)) - 1
)

sharpe_ratio = (
    (annualized_return - risk_free_rate)
    / (volatility / 100)
)


# Risk metrics
st.divider()
st.subheader("Risk Overview", anchor="risk-overview")

with st.container(key="risk_metrics"):
    a, b, c, d, e = st.columns(5)

    a.metric(
        "Total Return",
        f"{total_return:+.2f}%",
        help="Percentage gain or loss over the selected period.",
    )
    b.metric(
        "Annualized Volatility",
        f"{volatility:.2f}%",
        help="How much daily portfolio returns fluctuate, scaled to a year.",
    )
    c.metric(
        "Maximum Drawdown",
        f"{max_drawdown:.2f}%",
        help="Largest percentage drop from a previous portfolio peak.",
    )
    d.metric(
        "Asset Correlation" if holding_count == 2 else "Avg. Asset Correlation",
        f"{correlation:.3f}" if pd.notna(correlation) else "N/A",
        help="Average correlation of daily returns across stock pairs with a defined correlation. Includes all entered tickers.",
    )
    e.metric(
        "Sharpe Ratio",
        f"{sharpe_ratio:.2f}",
        help=f"Annualized return above a {risk_free_rate:.0%} risk-free rate per unit of annualized volatility.",
    )


# Performance chart
st.divider()
st.subheader("Portfolio Performance", anchor="portfolio-performance")

st.caption(f"Growth of an initial 100 {base_currency} investment")

benchmark = None
try:
    spy_prices = load_data(("SPY",), period)["SPY"]
    shared_prices = pd.concat(
        [portfolio.rename("Portfolio"), spy_prices], axis=1, join="inner"
    ).dropna()
    if len(shared_prices) >= 2:
        comparison_returns = (shared_prices.iloc[-1] / shared_prices.iloc[0] - 1) * 100
        benchmark = (
            shared_prices["SPY"] / shared_prices["SPY"].iloc[0]
            * shared_prices["Portfolio"].iloc[0]
        )
except Exception:
    # Benchmark data is optional. Keep the portfolio chart available.
    pass

if benchmark is not None:
    gap = comparison_returns["Portfolio"] - comparison_returns["SPY"]
    st.metric(
        "Portfolio vs. SPY",
        f"{gap:+.2f} pp",
        help="Portfolio return minus SPY return in percentage points over shared trading dates.",
    )
    st.caption(
        f"Portfolio {comparison_returns['Portfolio']:+.2f}% · "
        f"SPY {comparison_returns['SPY']:+.2f}% · "
        f"{benchmark.index[0]:%b %d, %Y} to {benchmark.index[-1]:%b %d, %Y}"
    )
else:
    st.caption("SPY benchmark unavailable for this period.")



# Premium interactive performance chart
fig = go.Figure()

stock_colors = (
    "#9CA3AF", "#64748B", "#A78BFA", "#34D399", "#FBBF24",
    "#F472B6", "#60A5FA", "#A3E635", "#FCA5A5", "#2DD4BF",
)
for ticker, color in zip(tickers, stock_colors):
    fig.add_trace(go.Scatter(
        x=normalized.index,
        y=normalized[ticker],
        name=ticker,
        mode="lines",
        line=dict(color=color, width=2),
    ))

fig.add_trace(go.Scatter(
    x=portfolio.index,
    y=portfolio,
    name="Your Portfolio",
    mode="lines",
    line=dict(color="#FF5A36", width=3)
))

if benchmark is not None:
    fig.add_trace(go.Scatter(
        x=benchmark.index,
        y=benchmark,
        name="SPY Benchmark",
        mode="lines",
        line=dict(color="#7DD3FC", width=2, dash="dash"),
    ))

fig.update_layout(
    height=480,
    paper_bgcolor="#FAFAFA",
    plot_bgcolor="#FAFAFA",
    font=dict(color="#171717", size=13),
    margin=dict(l=10, r=10, t=25, b=10),
    hovermode="x unified",
    legend=dict(
        orientation="h",
        yanchor="bottom",
        y=1.02,
        x=0
    ),
    xaxis=dict(
        showgrid=False,
        showline=False,
        title=None
    ),
    yaxis=dict(
        gridcolor="#EAEAEA",
        zeroline=False,
        title=f"Value ({base_currency})"
    )
)


# Axiom dark chart theme
fig.update_layout(
    template="plotly_dark",
    paper_bgcolor="#0E0F11",
    plot_bgcolor="#0E0F11",
    font=dict(color="#D4D4D8", size=13),
    legend=dict(
        font=dict(color="#D4D4D8", size=13)
    ),
    xaxis=dict(
        tickfont=dict(color="#A1A1AA"),
        showgrid=False
    ),
    yaxis=dict(
        tickfont=dict(color="#A1A1AA"),
        title_font=dict(color="#A1A1AA"),
        gridcolor="#292A2F"
    ),
    hoverlabel=dict(
        bgcolor="#191A1E",
        font=dict(color="#FFFFFF")
    )
)


st.plotly_chart(
    fig,
    width="stretch",
    theme=None,
    config={"displayModeBar": False}
)


# Drawdown
st.divider()
st.subheader("Portfolio Drawdown", anchor="portfolio-drawdown")
st.caption("How far the portfolio fell below its previous peak on each trading date.")

drawdown_fig = go.Figure(go.Scatter(
    x=drawdown.index,
    y=drawdown,
    mode="lines",
    fill="tozeroy",
    line=dict(color="#FF633E", width=2),
    fillcolor="rgba(255, 99, 62, 0.20)",
    hovertemplate="%{x|%b %d, %Y}<br>%{y:.2f}%<extra></extra>",
))
drawdown_fig.update_layout(
    template="plotly_dark",
    paper_bgcolor="#0E0F11",
    plot_bgcolor="#0E0F11",
    height=300,
    margin=dict(l=10, r=10, t=15, b=10),
    xaxis=dict(showgrid=False),
    yaxis=dict(ticksuffix="%", gridcolor="#292A2F"),
)
st.plotly_chart(drawdown_fig, width="stretch", theme=None, config={"displayModeBar": False})

if max_drawdown < 0:
    trough = drawdown.idxmin()
    recovery = drawdown.loc[trough:]
    recovery_dates = recovery.index[recovery >= 0]
    recovery_message = (
        f"Recovered on {recovery_dates[0]:%b %d, %Y}."
        if len(recovery_dates)
        else "The portfolio was still below that peak at the end of the period."
    )
    st.caption(f"Deepest drawdown was {max_drawdown:.2f}% on {trough:%b %d, %Y}. {recovery_message}")
else:
    st.caption("The portfolio stayed at or above its prior peaks throughout the period.")

# Holdings breakdown
st.divider()
st.subheader("Holdings Breakdown", anchor="portfolio-allocation")
st.caption(
    "Ending weights reflect how each holding moved in value. "
    "Contributions are in percentage points and add up to the portfolio return before rounding."
)

ending_values = position_values.iloc[-1]
holdings = pd.DataFrame({
    "Ticker": tickers,
    "Starting weight": weights.to_numpy(),
    "Ending weight": (ending_values / portfolio.iloc[-1] * 100).to_numpy(),
    "Return contribution": (ending_values - weights).to_numpy(),
})
st.dataframe(
    holdings,
    hide_index=True,
    width="stretch",
    column_config={
        "Starting weight": st.column_config.NumberColumn(format="%.2f%%"),
        "Ending weight": st.column_config.NumberColumn(format="%.2f%%"),
        "Return contribution": st.column_config.NumberColumn(format="%+.2f pp"),
    },
)

render_exposure(holdings)
render_comparison(weights, prices, period, load_data, base_currency)
render_risk_lab(stock_returns, portfolio, drawdown)
render_allocation_lab(prices, weights, portfolio, position_values, base_currency)
render_scenario_explorer(weights, load_data, base_currency)

st.divider()

st.caption(
    "Data: Yahoo Finance via yfinance · "
    "Adjusted historical prices · "
    "Buy-and-hold allocation without rebalancing · "
    "Educational use only · Past performance is not a guarantee"
)
