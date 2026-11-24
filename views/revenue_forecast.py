"""Revenue forecast page with seasonal, linear, and average-growth methods."""
import numpy as np
import pandas as pd
import plotly.express as px
import streamlit as st

from models import query
from serializers import forecast as serialize_forecast
from views.common import show, sidebar_list


def render(revenue_col):
    horizon = st.sidebar.slider("Forecast horizon (months)", 1, 24, 12)
    method = sidebar_list("Forecast method", ["Seasonal", "Linear trend", "Average growth"])
    hist = query(f"SELECT month, SUM({revenue_col}) revenue FROM v_booking WHERE {revenue_col} IS NOT NULL GROUP BY month ORDER BY month")
    if not len(hist):
        st.info("No data for this filter")
        return
    series = hist.set_index(pd.PeriodIndex(hist.month, freq="M")).revenue.astype(float).asfreq("M")
    series = series.interpolate(limit_direction="both")
    if method == "Seasonal":
        growth = series.tail(12).sum()/series.iloc[-24:-12].sum()-1 if len(series) >= 24 and series.iloc[-24:-12].sum() else 0
        values = [float(series.iloc[-12+i % 12])*(1+growth)**(i//12+1) for i in range(horizon)]
    elif method == "Linear trend":
        values = pd.Series(range(len(series), len(series)+horizon)).pipe(
            lambda x: np.polyval(np.polyfit(range(len(series)), series.values, 1), x)
        ).tolist()
    else:
        growth = series.pct_change().replace([float("inf"), -float("inf")], pd.NA).dropna().mean()
        values = [float(series.iloc[-1])*(1+(0 if pd.isna(growth) else growth))**(i+1) for i in range(horizon)]
    dates = pd.period_range(series.index[-1]+1, periods=horizon, freq="M").astype(str)
    residual = series.diff().dropna()
    band = 1.96*float(residual.std()) if len(residual) > 1 else 0
    result = serialize_forecast(dates, values, band)
    chart = pd.concat([
        hist.assign(type="History").rename(columns={"revenue": "value"})[["month", "value", "type"]],
        result[["month", "forecast_revenue"]].rename(columns={"forecast_revenue": "value"}).assign(type="Forecast"),
    ])
    fig = px.line(chart, x="month", y="value", color="type", title="Monthly revenue and forecast")
    fig.add_scatter(x=dates, y=result.upper_95, mode="lines", line={"width": 0}, showlegend=False, hoverinfo="skip")
    fig.add_scatter(x=dates, y=result.lower_95, mode="lines", line={"width": 0}, fill="tonexty", fillcolor="rgba(99,110,250,0.16)", name="95% band")
    direction = "above" if result.forecast_revenue.mean() >= series.iloc[-1] else "below"
    show(result, "Revenue forecast", fig, f"Average forecast revenue is {direction} the latest historical month. Seasonal repeats last year's monthly pattern; linear methods ignore seasonality.")
