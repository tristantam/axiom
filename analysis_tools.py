"""Interactive comparison and risk tools for Axiom."""

import pandas as pd
import plotly.graph_objects as go
import streamlit as st


def show_chart(fig, y_title=None):
    fig.update_layout(
        template="plotly_dark",
        paper_bgcolor="#0E0F11",
        plot_bgcolor="#0E0F11",
        margin=dict(l=12, r=12, t=30, b=12),
        height=350,
        yaxis_title=y_title,
    )
    st.plotly_chart(fig, width="stretch", theme=None, config={"displayModeBar": False})


def render_comparison(weights, prices, period, load_data, currency):
    st.divider()
    st.subheader("Compare Portfolios", anchor="compare-portfolios")
    if not st.checkbox("Enable portfolio comparison"):
        return

    if "comparison_holdings" not in st.session_state or st.button("Copy Portfolio A to B"):
        st.session_state.comparison_holdings = pd.DataFrame({
            "Ticker": weights.index,
            "Weight (%)": weights.to_numpy(dtype=float),
        })
        st.session_state.pop("comparison_editor", None)

    st.caption("Portfolio A uses the Builder. Edit Portfolio B below, with weights totaling 100%.")
    edited = st.data_editor(
        st.session_state.comparison_holdings,
        key="comparison_editor",
        hide_index=True,
        num_rows="dynamic",
        column_config={"Weight (%)": st.column_config.NumberColumn(min_value=0, max_value=100)},
    )
    benchmark = st.text_input("Comparison benchmark ticker", "SPY").strip().upper()
    starting_value = st.number_input(f"Starting investment ({currency})", min_value=1.0, value=10000.0, step=100.0)
    first_date, last_date = prices.index[0].date(), prices.index[-1].date()
    dates = st.date_input(
        "Comparison dates",
        (first_date, last_date),
        min_value=first_date,
        max_value=last_date,
        key=f"comparison_dates_{first_date}_{last_date}",
    )

    symbols = edited["Ticker"].fillna("").str.strip().str.upper()
    allocations = pd.to_numeric(edited["Weight (%)"], errors="coerce")
    if (
        not 1 <= len(symbols) <= 10 or (symbols == "").any() or symbols.duplicated().any()
        or allocations.isna().any() or not allocations.between(0, 100).all()
        or abs(allocations.sum() - 100) > 0.000001
    ):
        st.info("Enter 1–10 unique tickers for Portfolio B and set weights that total 100%.")
        return
    if len(dates) != 2 or dates[0] >= dates[1]:
        st.info("Choose two different comparison dates.")
        return

    all_symbols = tuple(dict.fromkeys([*weights.index, *symbols]))
    try:
        comparison_prices = load_data(all_symbols, period)
    except Exception as error:
        st.warning(f"Unable to compare portfolios: {error}")
        return

    dates_in_range = (comparison_prices.index.date >= dates[0]) & (
        comparison_prices.index.date <= dates[1]
    )
    comparison_prices = comparison_prices.loc[dates_in_range]
    if len(comparison_prices) < 3:
        st.info("Choose a date range with at least three shared trading days.")
        return

    if benchmark and benchmark not in comparison_prices:
        try:
            benchmark_prices = load_data((benchmark,), period)[benchmark]
        except Exception:
            st.caption(f"Benchmark data is unavailable for {benchmark}.")
        else:
            shared = comparison_prices.join(benchmark_prices, how="inner").dropna()
            if len(shared) >= 3:
                comparison_prices = shared
            else:
                st.caption(f"{benchmark} has too few shared trading days for this comparison.")

    normalized = comparison_prices / comparison_prices.iloc[0]
    curves = pd.DataFrame({
        "Portfolio A": normalized[weights.index].dot(weights / 100),
        "Portfolio B": normalized[list(symbols)].dot(pd.Series(allocations.to_numpy() / 100, index=symbols)),
    })
    if benchmark in normalized:
        curves[f"{benchmark} benchmark"] = normalized[benchmark]

    returns = curves.pct_change(fill_method=None).dropna()
    metrics = pd.DataFrame({
        "Total return": (curves.iloc[-1] - 1) * 100,
        "Annualized volatility": returns.std() * 252 ** 0.5 * 100,
        "Maximum drawdown": ((curves / curves.cummax() - 1) * 100).min(),
    }).T
    metrics["B − A (pp)"] = metrics["Portfolio B"] - metrics["Portfolio A"]
    metrics.index.name = "Metric (%)"
    st.dataframe(metrics.round(2), width="stretch")
    st.caption(f"Shared trading dates: {curves.index[0]:%b %d, %Y} to {curves.index[-1]:%b %d, %Y}.")
    fig = go.Figure()
    colors = ("#FF633E", "#A78BFA", "#7DD3FC")
    for name, color in zip(curves, colors):
        fig.add_scatter(x=curves.index, y=curves[name] * starting_value, name=name,
                        mode="lines", line=dict(color=color))
    show_chart(fig, f"Investment value ({currency})")


def render_risk_lab(stock_returns, portfolio, drawdown):
    st.divider()
    st.subheader("Risk Lab", anchor="risk-lab")
    correlation, rolling, monthly, episodes = st.tabs([
        "Correlation", "Rolling risk", "Monthly returns", "Worst drawdowns",
    ])

    with correlation:
        matrix = stock_returns.corr()
        fig = go.Figure(go.Heatmap(
            x=matrix.columns, y=matrix.index, z=matrix.to_numpy(),
            text=matrix.round(2).fillna("—").to_numpy(), texttemplate="%{text}",
            zmin=-1, zmax=1, colorscale="RdBu", reversescale=True,
        ))
        show_chart(fig)

    with rolling:
        window = st.selectbox("Rolling window (trading days)", [21, 63, 126, 252])
        daily = portfolio.pct_change(fill_method=None)
        if daily.count() < window:
            st.info("Choose a shorter window or a longer historical period.")
        else:
            fig = go.Figure()
            fig.add_scatter(x=portfolio.index, y=(portfolio / portfolio.shift(window) - 1) * 100,
                            name="Rolling return", line=dict(color="#FF633E"))
            fig.add_scatter(x=portfolio.index, y=daily.rolling(window).std() * 252 ** 0.5 * 100,
                            name="Annualized volatility", line=dict(color="#7DD3FC"))
            show_chart(fig, "Percent")

    with monthly:
        monthly_values = portfolio.resample("ME").last().pct_change(fill_method=None).dropna() * 100
        if monthly_values.empty:
            st.info("Choose a longer historical period to see monthly returns.")
        else:
            st.caption("Returns are measured from the prior month-end. The latest month may be partial.")
            calendar = pd.DataFrame({
                "Year": monthly_values.index.year,
                "Month": monthly_values.index.month,
                "Return": monthly_values.to_numpy(),
            }).pivot(index="Year", columns="Month", values="Return").reindex(columns=range(1, 13))
            labels = list(pd.date_range("2025-01-01", periods=12, freq="MS").strftime("%b"))
            fig = go.Figure(go.Heatmap(
                x=labels, y=calendar.index.astype(str), z=calendar.to_numpy(),
                text=calendar.round(1).fillna("—").to_numpy(), texttemplate="%{text}",
                zmid=0, colorscale="RdBu", hovertemplate="%{y} %{x}: %{z:.2f}%<extra></extra>",
            ))
            show_chart(fig)

    with episodes:
        below_peak = drawdown < 0
        changes = below_peak.ne(below_peak.shift(fill_value=False)).cumsum()
        rows = []
        for _, episode in drawdown[below_peak].groupby(changes):
            start = drawdown.index.get_loc(episode.index[0])
            end = drawdown.index.get_loc(episode.index[-1]) + 1
            peak = drawdown.index[start - 1]
            recovery = drawdown.index[end] if end < len(drawdown) else None
            rows.append({
                "Peak": peak.date().isoformat(),
                "Trough": episode.idxmin().date().isoformat(),
                "Drawdown (%)": round(episode.min(), 2),
                "Recovered": recovery.date().isoformat() if recovery is not None else "Open",
                "Days underwater": ((recovery or drawdown.index[-1]) - peak).days,
            })
        if rows:
            st.dataframe(pd.DataFrame(rows).sort_values("Drawdown (%)").head(10),
                         hide_index=True, width="stretch")
        else:
            st.caption("No drawdown episodes in this period.")


def simulate_rebalancing(prices, weights, frequency, cost_bps):
    """Rebalance to target weights at completed period ends using close prices."""
    targets = weights / 100
    shares = targets * 100 / prices.iloc[0]
    periods = prices.index.to_period(frequency)
    rebalance_dates = set(prices.index[:-1][periods[:-1] != periods[1:]])
    values, weight_history, trades = [], [], []
    cost_rate = cost_bps / 10_000

    for date, close in prices.iterrows():
        positions = shares * close
        total = positions.sum()
        if date in rebalance_dates:
            # Solve for the target portfolio value after paying for both sides.
            low, high = 0.0, total
            for _ in range(40):
                candidate = (low + high) / 2
                traded = (targets * candidate - positions).abs().sum()
                if candidate + traded * cost_rate > total:
                    high = candidate
                else:
                    low = candidate
            new_positions = targets * low
            traded = (new_positions - positions).abs().sum()
            if traded > 1e-8:
                trades.append((date, traded, traded * cost_rate))
                positions = new_positions
                total = positions.sum()
                shares = positions / close
        values.append(total)
        weight_history.append(positions / total * 100)

    return (
        pd.Series(values, index=prices.index),
        pd.DataFrame(weight_history, index=prices.index),
        pd.DataFrame(trades, columns=["Date", "Traded ($)", "Cost ($)"]),
    )


def render_allocation_lab(prices, weights, portfolio, position_values, currency):
    st.divider()
    st.subheader("Allocation Lab", anchor="allocation-lab")
    st.caption(f"See how a rebalancing schedule would have changed a 100 {currency} starting portfolio.")
    frequency_col, cost_col = st.columns(2)
    frequency = frequency_col.selectbox("Rebalance frequency", ["Monthly", "Quarterly"])
    cost_bps = cost_col.number_input("Trading cost (basis points)", 0, 100, 0, step=1,
                                      help="Applied to the dollar amount of each buy and sell. 100 basis points equals 1%.")
    values, rebalanced_weights, trades = simulate_rebalancing(
        prices, weights, "M" if frequency == "Monthly" else "Q", cost_bps,
    )
    st.caption("Trades use closing prices at completed period ends. The simulation excludes taxes.")

    summary = pd.DataFrame({
        "Buy and hold": [portfolio.iloc[-1] - 100, (portfolio / portfolio.cummax() - 1).min() * 100],
        f"{frequency} rebalancing": [values.iloc[-1] - 100, (values / values.cummax() - 1).min() * 100],
    }, index=["Total return (%)", "Maximum drawdown (%)"])
    st.dataframe(summary.round(2), width="stretch")

    fig = go.Figure()
    fig.add_scatter(x=portfolio.index, y=portfolio, name="Buy and hold", line=dict(color="#FF633E"))
    fig.add_scatter(x=values.index, y=values, name=f"{frequency} rebalancing", line=dict(color="#A78BFA"))
    show_chart(fig, f"Investment value ({currency})")

    strategy = st.radio("Weight drift strategy", ["Buy and hold", "Rebalancing"], horizontal=True)
    holding_weights = (
        position_values.div(portfolio, axis=0) * 100 if strategy == "Buy and hold" else rebalanced_weights
    )
    fig = go.Figure()
    for ticker in holding_weights:
        fig.add_scatter(x=holding_weights.index, y=holding_weights[ticker], name=ticker, stackgroup="weights")
    fig.update_yaxes(range=[0, 100], ticksuffix="%")
    show_chart(fig, "Holding weight")

    st.caption(
        f"Rebalances: {len(trades)} · "
        f"{trades['Traded ($)'].sum():.2f} {currency} traded across buys and sells · "
        f"{trades['Cost ($)'].sum():.2f} {currency} in trading costs"
    )
    if not trades.empty:
        with st.expander("Rebalance history"):
            st.dataframe(
                trades.rename(columns={"Traded ($)": f"Traded ({currency})", "Cost ($)": f"Cost ({currency})"}).round(4),
                hide_index=True, width="stretch",
            )


def render_scenario_explorer(weights, load_data, currency):
    st.divider()
    st.subheader("Scenario Explorer", anchor="scenario-explorer")
    historical, hypothetical = st.tabs(["Historical replay", "What-if shocks"])

    with historical:
        scenarios = {
            "COVID-19 selloff": ("2020-02-19", "2020-03-23"),
            "2022 equity selloff": ("2022-01-03", "2022-10-12"),
            "Q4 2018 selloff": ("2018-09-20", "2018-12-24"),
        }
        scenario = st.selectbox("Historical scenario", list(scenarios))
        start, end = scenarios[scenario]
        st.caption(f"{start} to {end}. Replays your current starting weights as a buy-and-hold portfolio.")
        if st.checkbox("Load historical replay"):
            try:
                prices = load_data(tuple(weights.index), None, start=start, end=end)
            except Exception as error:
                st.warning(f"Unable to replay this scenario: {error}")
            else:
                first, last = prices.index[[0, -1]]
                if (
                    (first.date() - pd.Timestamp(start).date()).days > 7
                    or (pd.Timestamp(end).date() - last.date()).days > 7
                ):
                    st.warning("The holdings do not share enough price history to cover this scenario.")
                else:
                    curves = prices.div(prices.iloc[0]).mul(100)
                    curves["Your Portfolio"] = curves.dot(weights / 100)
                    portfolio = curves["Your Portfolio"]
                    st.metric("Scenario return", f"{portfolio.iloc[-1] - 100:+.2f}%")
                    st.caption(f"Shared trading dates: {first:%b %d, %Y} to {last:%b %d, %Y}.")
                    fig = go.Figure()
                    for name in curves:
                        style = dict(color="#FF633E", width=3) if name == "Your Portfolio" else {}
                        fig.add_scatter(x=curves.index, y=curves[name], name=name, line=style)
                    show_chart(fig, f"Value ({currency})")

    with hypothetical:
        st.caption("Enter a one-time price move for each holding. Axiom applies your starting weights.")
        shocks = {}
        for ticker in weights.index:
            shocks[ticker] = st.number_input(
                f"{ticker} price move (%)", min_value=-100.0, value=0.0,
                step=1.0, key=f"scenario_shock_{ticker}",
            )
        moves = pd.Series(shocks)
        contributions = moves * weights / 100
        st.metric("Simulated portfolio move", f"{contributions.sum():+.2f}%")
        st.dataframe(pd.DataFrame({
            "Starting weight (%)": weights,
            "Price move (%)": moves,
            "Contribution (pp)": contributions,
        }).rename_axis("Ticker").round(2), width="stretch")
