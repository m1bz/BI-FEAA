"""Revenue forecast page with seasonal, linear, and average-growth methods."""

import pandas as pd
import plotly.express as px
import streamlit as st

from forecasting import (
    available_methods, backtest_description, forecast_backtest,
    forecast_monthly, full_month_history, prepare_monthly_series,
)
from models import query
from views.common import show, sidebar_list


def render(revenue_col):
    horizon = st.sidebar.slider("Forecast horizon (months)", 1, 24, 12)
    monthly = query(
        f"SELECT month, COALESCE(SUM({revenue_col}), 0) revenue, "
        "MIN(pickup_date) first_pickup, MAX(pickup_date) last_pickup "
        "FROM v_booking GROUP BY month ORDER BY month"
    )
    if monthly.empty:
        st.info("No bookings available.")
        return
    hist = full_month_history(
        monthly[["month", "revenue"]],
        pd.Timestamp(monthly.first_pickup.min()).date(),
        pd.Timestamp(monthly.last_pickup.max()).date(),
    )
    if hist.empty:
        st.info("At least one complete calendar month is needed.")
        return
    method = sidebar_list("Forecast method", available_methods(len(hist)))
    series = prepare_monthly_series(hist)
    result = forecast_monthly(series, horizon, method)
    chart = pd.concat(
        [
            hist.assign(type="History").rename(columns={"revenue": "value"})[
                ["month", "value", "type"]
            ],
            result[["month", "forecast_revenue"]]
            .rename(columns={"forecast_revenue": "value"})
            .assign(type="Forecast"),
        ]
    )
    fig = px.line(
        chart, x="month", y="value", color="type", title="Monthly revenue and forecast"
    )
    fig.add_scatter(
        x=result.month,
        y=result.upper_95,
        mode="lines",
        line={"width": 0},
        showlegend=False,
        hoverinfo="skip",
    )
    fig.add_scatter(
        x=result.month,
        y=result.lower_95,
        mode="lines",
        line={"width": 0},
        fill="tonexty",
        fillcolor="rgba(99,110,250,0.16)",
        name="Indicative variation band",
    )
    direction = (
        "above" if result.forecast_revenue.mean() >= series.iloc[-1] else "below"
    )
    show(
        result,
        "Revenue forecast",
        fig,
        f"Average forecast revenue is {direction} the latest historical month.",
    )
    st.caption(backtest_description(forecast_backtest(series, method)))
    st.caption("The forecast uses complete calendar months. Missing months inside that range count as zero.")
    if (result.forecast_revenue < 0).any():
        st.warning("The selected model produced negative revenue in some months.")
