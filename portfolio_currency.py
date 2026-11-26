"""Convert adjusted close prices to one portfolio currency."""

import pandas as pd
import streamlit as st
import yfinance as yf


@st.cache_data(ttl=3600)
def quote_currency(symbol):
    try:
        currency = yf.Ticker(symbol).fast_info["currency"]
    except Exception as error:
        raise ValueError(f"Unable to determine the quote currency for {symbol}.") from error
    if not currency:
        raise ValueError(f"Unable to determine the quote currency for {symbol}.")
    return currency


def load_converted_prices(tickers, period, *, base_currency, load_prices, start=None, end=None):
    prices = load_prices(tickers, period, start=start, end=end)
    converted = prices.copy()
    rates = {}
    subunits = {"GBp": "GBP", "GBX": "GBP", "ZAc": "ZAR", "ILA": "ILS"}

    for symbol in tickers:
        quote = quote_currency(symbol)
        source = subunits.get(quote, quote)
        if source != quote:
            converted[symbol] = converted[symbol] / 100
        if source == base_currency:
            continue

        if source not in rates:
            pair = f"{source}{base_currency}=X"
            # Include the previous FX close when a replay starts on a market holiday.
            fx_start = (
                (pd.Timestamp(start) - pd.Timedelta(days=7)).date().isoformat()
                if start is not None else None
            )
            try:
                series = load_prices((pair,), period, start=fx_start, end=end)[pair]
            except Exception as error:
                raise ValueError(f"Historical exchange rates are unavailable for {source} to {base_currency}.") from error
            rates[source] = series.sort_index().reindex(
                prices.index, method="ffill", tolerance=pd.Timedelta(days=7),
            )
        converted[symbol] = converted[symbol] * rates[source]

    converted = converted.dropna()
    if len(converted) < 3:
        raise ValueError("Not enough trading dates have both stock prices and exchange rates.")
    return converted
