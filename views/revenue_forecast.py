"""Revenue forecast page with seasonal, linear, and average-growth methods."""

import pandas as pd
import plotly.express as px
import streamlit as st

from forecasting import forecast_monthly, prepare_monthly_series
from models import query
from views.common import show, sidebar_list


def render(revenue_col):
    horizon = st.sidebar.slider("Forecast horizon (months)", 1, 24, 12)
    method = sidebar_list(
        "Forecast method", ["Seasonal", "Linear trend", "Average growth"]
    )
    hist = query(
        f"SELECT month, SUM({revenue_col}) revenue FROM v_booking WHERE {revenue_col} IS NOT NULL GROUP BY month ORDER BY month"
    )
    if not len(hist):
        st.info("No data for this filter")
        return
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
        f"Average forecast revenue is {direction} the latest historical month. Seasonal repeats last year's monthly pattern; linear methods ignore seasonality.",
    )
