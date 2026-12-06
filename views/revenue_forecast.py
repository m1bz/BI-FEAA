"""Revenue forecast page with seasonal, linear, average-growth, and dynamic bounds."""

import pandas as pd
import plotly.express as px
import streamlit as st

from forecasting import (
    CONFIDENCE_Z,
    available_methods,
    backtest_description,
    forecast_backtest,
    forecast_monthly,
    full_month_history,
    prepare_monthly_series,
)
from models import categories, query
from views.common import show, sidebar_list


def render(revenue_col):
    horizon = st.sidebar.slider("Forecast horizon (months)", 1, 24, 12)
    category = sidebar_list("Category", ["All"] + categories())
    confidence_options = ["80%", "90%", "95%", "99%", "No band"]
    confidence = st.sidebar.selectbox(
        "Confidence band",
        confidence_options,
        index=confidence_options.index("95%"),
    )
    scale_with_horizon = st.sidebar.checkbox(
        "Scale band with horizon",
        value=True,
        disabled=confidence == "No band",
        help="Widen the indicative band as √h across future months.",
    )

    condition, params = ("", []) if category == "All" else (" WHERE category = ?", [category])
    monthly = query(
        f"SELECT month, COALESCE(SUM({revenue_col}), 0) revenue, "
        "MIN(pickup_date) first_pickup, MAX(pickup_date) last_pickup "
        f"FROM v_booking{condition} GROUP BY month ORDER BY month",
        params,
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
    result = forecast_monthly(
        series,
        horizon,
        method,
        confidence=confidence,
        scale_with_horizon=scale_with_horizon,
    )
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
    title_suffix = f" ({category})" if category != "All" else ""
    fig = px.line(
        chart, x="month", y="value", color="type",
        title=f"Monthly revenue and forecast{title_suffix}",
    )
    if confidence != "No band" and CONFIDENCE_Z[confidence] > 0:
        fig.add_scatter(
            x=result.month,
            y=result.upper_bound,
            mode="lines",
            line={"width": 0},
            showlegend=False,
            hoverinfo="skip",
        )
        fig.add_scatter(
            x=result.month,
            y=result.lower_bound,
            mode="lines",
            line={"width": 0},
            fill="tonexty",
            fillcolor="rgba(99,110,250,0.16)",
            name=f"{confidence} indicative band",
        )

    display_df = result.copy()
    if confidence == "No band":
        display_df = display_df[["month", "forecast_revenue"]]
    else:
        display_df = display_df.rename(columns={
            "lower_bound": f"lower_{confidence}",
            "upper_bound": f"upper_{confidence}",
        })

    direction = (
        "above" if result.forecast_revenue.mean() >= series.iloc[-1] else "below"
    )
    show(
        display_df,
        f"Revenue forecast{title_suffix}",
        fig,
        f"Average forecast revenue is {direction} the latest historical month.",
    )
    st.caption(backtest_description(forecast_backtest(series, method)))
    st.caption("The forecast uses complete calendar months. Missing months inside that range count as zero.")
    if (result.forecast_revenue < 0).any():
        st.warning("The selected model produced negative revenue in some months.")
