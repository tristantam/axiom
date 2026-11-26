"""Portfolio exposure by listing metadata and allocation."""

import pandas as pd
import plotly.graph_objects as go
import streamlit as st
import yfinance as yf

from analysis_tools import show_chart
from portfolio_currency import quote_currency


@st.cache_data(ttl=3600)
def listing_metadata(symbol):
    try:
        info = yf.Ticker(symbol).get_info()
    except Exception:
        info = {}
    currency = info.get("currency")
    if not currency:
        try:
            currency = quote_currency(symbol)
        except ValueError:
            currency = None
    return {
        "Sector": info.get("sector") or "Unknown",
        "Listing market": info.get("fullExchangeName") or info.get("exchange") or "Unknown",
        "Quote currency": currency or "Unknown",
    }


def preview_weights(weights, ticker, target):
    remaining = weights.drop(ticker)
    if remaining.sum():
        remaining = remaining / remaining.sum() * (100 - target)
    else:
        remaining = remaining.copy()
        remaining[:] = (100 - target) / len(remaining)
    result = weights.copy()
    result.loc[remaining.index] = remaining
    result.loc[ticker] = target
    return result


def render_exposure(holdings):
    st.divider()
    st.subheader("Portfolio Exposure", anchor="portfolio-exposure")
    if not st.checkbox("Show exposure breakdown"):
        return

    st.caption("Exposure uses each ticker’s listing metadata. ETFs are shown as listed holdings.")
    frame = holdings.set_index("Ticker")
    metadata = pd.DataFrame.from_dict(
        {ticker: listing_metadata(ticker) for ticker in frame.index}, orient="index",
    )
    group_col, weight_col = st.columns(2)
    dimension = group_col.selectbox("Group exposure by", ["Sector", "Listing market", "Quote currency"])
    basis = weight_col.radio("Exposure weight basis", ["Starting weight", "Ending weight"], horizontal=True)
    weights = frame[basis]
    groups = metadata[dimension]
    current = weights.groupby(groups).sum().sort_values(ascending=False)

    focus = st.selectbox("Explore an exposure group", current.index)
    details = frame.loc[groups.eq(focus), ["Starting weight", "Ending weight", "Return contribution"]]
    st.dataframe(details.round(2), width="stretch", column_config={
        "Starting weight": st.column_config.NumberColumn(format="%.2f%%"),
        "Ending weight": st.column_config.NumberColumn(format="%.2f%%"),
        "Return contribution": st.column_config.NumberColumn(format="%+.2f pp"),
    })

    fig = go.Figure(go.Bar(x=current.index, y=current, name="Current", marker_color="#FF633E"))
    if st.checkbox("Preview a weight change"):
        ticker = st.selectbox("Holding to adjust", frame.index)
        target = st.slider(
            "Preview weight (%)", 0.0, 100.0, float(round(weights[ticker], 1)),
            step=0.1, key=f"exposure_target_{ticker}_{basis}",
        )
        preview = preview_weights(weights, ticker, target).groupby(groups).sum().reindex(current.index)
        fig.add_bar(x=preview.index, y=preview, name="Preview", marker_color="#7DD3FC")
        fig.update_layout(barmode="group")
        st.caption("Other holdings split the remainder proportionally. If all other weights are zero, they split it equally.")
    show_chart(fig, "Portfolio weight (%)")
