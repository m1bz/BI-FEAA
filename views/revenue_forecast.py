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
    bounds_mode = st.sidebar.radio(
        "Forecast bounds", ["Historical variation", "Custom margins"],
        help="Custom margins set the percentage below and above each monthly forecast.",
    )
    if bounds_mode == "Custom margins":
        lower_margin = st.sidebar.number_input(
            "Below forecast (%)", min_value=0.0,
            value=10.0, step=1.0, key="forecast_lower_margin_pct",
            help="Percentage of each month's forecast magnitude to subtract. Enter 10 for 10%.",
        )
        upper_margin = st.sidebar.number_input(
            "Above forecast (%)", min_value=0.0,
            value=10.0, step=1.0, key="forecast_upper_margin_pct",
            help="Percentage of each month's forecast magnitude to add. Enter 10 for 10%.",
        )
        result = result.rename(columns={"lower_95": "lower_bound", "upper_95": "upper_bound"})
        result["lower_bound"] = result.forecast_revenue - result.forecast_revenue.abs() * lower_margin / 100
        result["upper_bound"] = result.forecast_revenue + result.forecast_revenue.abs() * upper_margin / 100
        lower_column, upper_column = "lower_bound", "upper_bound"
        band_label = "Custom bounds"
    else:
        lower_column, upper_column = "lower_95", "upper_95"
        band_label = "Indicative variation band"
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
        y=result[upper_column],
        mode="lines",
        line={"width": 0},
        showlegend=False,
        hoverinfo="skip",
    )
    fig.add_scatter(
        x=result.month,
        y=result[lower_column],
        mode="lines",
        line={"width": 0},
        fill="tonexty",
        fillcolor="rgba(99,110,250,0.16)",
        name=band_label,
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
    if bounds_mode == "Custom margins":
        st.caption("Custom bounds apply your percentages to each month's forecast magnitude; they do not represent a 95% prediction interval.")
    st.caption("The forecast uses complete calendar months. Missing months inside that range count as zero.")
    if (result.forecast_revenue < 0).any():
        st.warning("The selected model produced negative revenue in some months.")
