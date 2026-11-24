"""Price impact page for an assumed demand elasticity scenario."""

import plotly.express as px
import streamlit as st

from models import query
from serializers import price_scenario
from views.common import show, sidebar_list


def render(revenue_col):
    price_change = st.sidebar.slider("Price change (%)", -30, 30, 0) / 100
    elasticity = st.sidebar.slider(
        "Elasticity assumption (not estimated from data)", -3.0, 0.0, -0.8, 0.1
    )
    categories = ["All"] + query(
        "SELECT DISTINCT category FROM v_booking ORDER BY category"
    ).category.tolist()
    category = sidebar_list("Category", categories)
    baseline = query(
        f"SELECT category, SUM({revenue_col}) baseline FROM v_booking WHERE year=2025 AND {revenue_col} IS NOT NULL GROUP BY category"
    )
    if category != "All":
        baseline = baseline[baseline.category.eq(category)]
    result = price_scenario(baseline, price_change, elasticity)
    fig = (
        px.bar(
            result,
            x="category",
            y=["baseline", "scenario"],
            barmode="group",
            title="2025 baseline vs price scenario",
        )
        if not result.empty
        else None
    )
    change = result.delta.sum()
    direction = (
        "increases" if change > 0 else "decreases" if change < 0 else "is unchanged"
    )
    insight = f"Selected scenario revenue {direction}; total change: {change:+,.2f}."
    show(result, "Price impact", fig, insight)
    st.caption(
        f"Scenario uses price change {price_change:+.0%} and elasticity {elasticity:.1f}; costs held fixed. Assumption, not estimated demand response."
    )
