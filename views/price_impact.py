"""Price impact page for user-selected price and demand changes."""

import plotly.express as px
import streamlit as st

from models import query
from serializers import price_scenario
from views.common import show, sidebar_list


def render(revenue_col):
    price_change = st.sidebar.slider("Price change (%)", -30, 30, 0) / 100
    demand_change = st.sidebar.slider(
        "Demand change (%)", -100, 100, 0,
        help="Negative values mean fewer rentals; this assumption is entered directly, not estimated from the data.",
    ) / 100
    categories = ["All"] + query(
        "SELECT DISTINCT category FROM v_booking ORDER BY category"
    ).category.tolist()
    category = sidebar_list("Category", categories)
    baseline = query(
        f"SELECT category, SUM({revenue_col}) baseline FROM v_booking WHERE year=2025 AND {revenue_col} IS NOT NULL GROUP BY category"
    )
    if category != "All":
        baseline = baseline[baseline.category.eq(category)]
    result = price_scenario(baseline, price_change, demand_change)
    if not result.empty:
        baseline_total, scenario_total = result[["baseline", "scenario"]].sum()
        delta = (scenario_total / baseline_total - 1) if baseline_total else None
        columns = st.columns(2)
        columns[0].metric("2025 baseline revenue", f"{baseline_total:,.2f}")
        columns[1].metric("Scenario revenue", f"{scenario_total:,.2f}", f"{delta:+.2%}" if delta is not None else None)
        if baseline_total:
            break_even = 1 / (1 + price_change) - 1
            st.caption(f"At this price, a {break_even:+.1%} change in demand keeps revenue at the baseline.")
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
        f"Scenario uses price change {price_change:+.0%} and demand change {demand_change:+.0%}; costs held fixed. Demand change is a user assumption, not estimated from the data."
    )
