"""Single-symbol research using Yahoo Finance price history."""

import pandas as pd
import plotly.graph_objects as go
import streamlit as st
import yfinance as yf
from plotly.subplots import make_subplots

from stock_fundamentals import render_fundamentals


@st.cache_data(ttl=900)
def get_stock_history(symbol, period):
    ticker = yf.Ticker(symbol)
    history = ticker.history(period=period, auto_adjust=False, raise_errors=True)
    if history.empty or "Close" not in history:
        raise ValueError("No closing prices were returned.")
    history = history.dropna(subset=["Close"])
    if history.empty:
        raise ValueError("No closing prices were returned.")
    return history, ticker.history_metadata.get("currency", "")


def render_stock_research():
    st.divider()
    st.subheader("Stock Research", anchor="stock-research")
    st.caption("Use a Yahoo Finance symbol. Examples include AAPL, SHOP.TO, and 7203.T.")
    with st.form("stock_research_lookup"):
        ticker_col, period_col = st.columns(2)
        symbol = ticker_col.text_input("Research ticker", "AAPL").strip().upper()
        period = period_col.selectbox("Research period", ["1mo", "3mo", "6mo", "1y", "2y", "5y", "max"], index=3)
        if st.form_submit_button("Look up stock"):
            st.session_state.stock_research_query = (symbol, period)

    query = st.session_state.get("stock_research_query")
    if query is None:
        return
    symbol, period = query
    if not symbol or any(character.isspace() for character in symbol):
        st.info("Enter a single Yahoo Finance ticker symbol.")
        return
    try:
        history, currency = get_stock_history(symbol, period)
    except Exception:
        st.warning(f"Price history is unavailable for {symbol}. Check the symbol or try another period.")
        return

    close = history["Close"]
    last_close = close.iloc[-1]
    change = (last_close / close.iloc[-2] - 1) * 100 if len(close) >= 2 else None
    st.markdown(f"**{symbol}** · {close.index[0]:%b %d, %Y} to {close.index[-1]:%b %d, %Y}")
    latest, performance, high, low = st.columns(4)
    latest.metric("Last close", f"{last_close:,.2f} {currency}".strip(),
                  delta=f"{change:+.2f}% vs. prior close" if change is not None else None)
    performance.metric("Price return", f"{(last_close / close.iloc[0] - 1) * 100:+.2f}%")
    high.metric("Period high", f"{history['High'].max():,.2f}")
    low.metric("Period low", f"{history['Low'].min():,.2f}")

    chart_col, indicator_col = st.columns(2)
    chart_type = chart_col.radio("Price chart", ["Line", "Candlestick"], horizontal=True)
    indicators = indicator_col.multiselect("Moving averages", ["20 days", "50 days", "200 days"])
    show_volume = st.checkbox("Show trading volume", value=True)
    fig = make_subplots(
        rows=2 if show_volume else 1, cols=1, shared_xaxes=True,
        row_heights=[0.75, 0.25] if show_volume else [1],
        vertical_spacing=0.05,
    )
    if chart_type == "Candlestick":
        fig.add_trace(go.Candlestick(
            x=history.index, open=history["Open"], high=history["High"],
            low=history["Low"], close=close, name="Price",
        ), row=1, col=1)
    else:
        fig.add_trace(go.Scatter(x=history.index, y=close, name="Close",
                                 line=dict(color="#FF633E")), row=1, col=1)

    for label, days, color in (
        ("20 days", 20, "#7DD3FC"), ("50 days", 50, "#A78BFA"), ("200 days", 200, "#FBBF24"),
    ):
        if label in indicators:
            if len(close) < days:
                st.caption(f"The {label} average needs at least {days} trading sessions.")
            else:
                fig.add_trace(go.Scatter(x=history.index, y=close.rolling(days).mean(),
                                         name=f"{days}-day average", line=dict(color=color)), row=1, col=1)
    if show_volume:
        fig.add_trace(go.Bar(x=history.index, y=history["Volume"], name="Volume",
                             marker_color="#64748B"), row=2, col=1)
        fig.update_yaxes(title_text="Shares", row=2, col=1)
    fig.update_yaxes(title_text=currency or "Quote currency", row=1, col=1)
    fig.update_xaxes(rangeslider_visible=False)
    fig.update_layout(
        template="plotly_dark", paper_bgcolor="#0E0F11", plot_bgcolor="#0E0F11",
        height=480, hovermode="x unified", dragmode="zoom",
        legend=dict(orientation="h"), margin=dict(l=12, r=12, t=20, b=12),
    )
    st.plotly_chart(fig, width="stretch", theme=None, config={"displaylogo": False})
    st.caption("Price return uses closing prices in the quote currency and excludes dividends.")
    with st.expander("Recent trading data"):
        recent = history[["Open", "High", "Low", "Close", "Volume"]].tail(20).iloc[::-1].copy()
        recent.index = pd.Index(recent.index.date, name="Trading date")
        st.dataframe(recent, width="stretch")


def render_stock_comparison(load_prices, currency):
    st.divider()
    st.subheader("Compare Stocks", anchor="compare-stocks")
    with st.form("stock_comparison_form"):
        first, second, history = st.columns(3)
        a = first.selectbox(
            "Compare first ticker", ["AAPL", "MSFT", "NVDA", "SHOP.TO", "7203.T"],
            accept_new_options=True,
        )
        b = second.selectbox(
            "Compare second ticker", ["MSFT", "AAPL", "NVDA", "SHOP.TO", "7203.T"],
            accept_new_options=True,
        )
        period = history.selectbox("Stock comparison period", ["6mo", "1y", "2y", "5y"], index=1)
        if st.form_submit_button("Compare stocks"):
            st.session_state.stock_comparison = ((a or "").strip().upper(), (b or "").strip().upper(), period)

    if "stock_comparison" not in st.session_state:
        return
    a, b, period = st.session_state.stock_comparison
    if not a or not b or a == b:
        st.info("Choose two different ticker symbols.")
        return
    try:
        prices = load_prices((a, b), period)
    except Exception as error:
        st.warning(f"Unable to compare these stocks: {error}")
        return

    normalized = prices / prices.iloc[0] * 100
    daily = prices.pct_change(fill_method=None).dropna()
    stats = pd.DataFrame({
        "Total return (%)": normalized.iloc[-1] - 100,
        "Annualized volatility (%)": daily.std() * 252 ** 0.5 * 100,
        "Worst drawdown (%)": (prices / prices.cummax() - 1).min() * 100,
    })
    st.caption(
        f"{currency} · Shared trading dates from {prices.index[0]:%b %d, %Y} "
        f"to {prices.index[-1]:%b %d, %Y} · Daily return correlation {daily[a].corr(daily[b]):.2f}"
    )

    st.markdown("#### Decision overview")
    priority = st.radio(
        "What matters most to you?",
        ["Higher historical return", "Smoother price moves", "Smaller peak-to-trough loss"],
        horizontal=True,
    )
    metrics = {
        "Higher historical return": ("Total return (%)", True),
        "Smoother price moves": ("Annualized volatility (%)", False),
        "Smaller peak-to-trough loss": ("Worst drawdown (%)", True),
    }
    column, higher_is_better = metrics[priority]
    ranked = stats[column].round(2).sort_values(ascending=not higher_is_better)
    if ranked.iloc[0] == ranked.iloc[1]:
        st.info(f"{a} and {b} tied on this measure at {ranked.iloc[0]:.2f}%.")
    else:
        winner, other = ranked.index
        st.info(
            f"{winner} led on your selected measure over this period. "
            f"{column.removesuffix(' (%)')} was {ranked.iloc[0]:.2f}% for {winner} "
            f"versus {ranked.iloc[1]:.2f}% for {other}."
        )
    return_leader = stats["Total return (%)"].round(2)
    volatility_leader = stats["Annualized volatility (%)"].round(2)
    if (
        return_leader[a] != return_leader[b]
        and volatility_leader[a] != volatility_leader[b]
        and return_leader.idxmax() != volatility_leader.idxmin()
    ):
        st.write(
            f"{return_leader.idxmax()} delivered the higher return, while "
            f"{volatility_leader.idxmin()} had lower volatility."
        )
    st.caption("This overview uses historical prices. Valuation, earnings, and your investment horizon are outside this comparison.")
    st.dataframe(stats.round(2), width="stretch")
    fig = go.Figure()
    for symbol, color in zip((a, b), ("#FF633E", "#7DD3FC")):
        fig.add_scatter(x=normalized.index, y=normalized[symbol], name=symbol, line=dict(color=color))
    fig.update_layout(hovermode="x unified")
    from analysis_tools import show_chart
    show_chart(fig, f"Growth of 100 {currency}")
    render_fundamentals(stats, currency, prices.index[0].date(), prices.index[-1].date())
