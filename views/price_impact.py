"""Price impact page for user-selected baseline year, price, and demand changes."""

import plotly.express as px
import streamlit as st

from models import categories, query, years
from views.common import show, sidebar_list


def compute_price_scenario(baseline, price_change, demand_change):
    """Add scenario revenue and deltas using explicit price and demand changes."""
    result = baseline.copy()
    result["scenario"] = result.baseline * (1 + price_change) * (1 + demand_change)
    result["delta"] = result.scenario - result.baseline
    result["delta_pct"] = (100 * result.delta / result.baseline).where(result.baseline.ne(0))
    return result


def render(revenue_col):
    available_years = sorted(years(), reverse=True)
    year_options = [str(y) for y in available_years] + ["All years"]
    selected_year = sidebar_list("Baseline year", year_options)

    price_change = st.sidebar.slider("Price change (%)", -30, 30, 0) / 100
    demand_change = st.sidebar.slider(
        "Demand change (%)", -100, 100, 0,
        help="Negative values mean fewer rentals; this assumption is entered directly, not estimated from the data.",
    ) / 100
    category = sidebar_list("Category", ["All"] + categories())

    clauses = [f"{revenue_col} IS NOT NULL"]
    params = []
    if selected_year != "All years":
        clauses.append("year = ?")
        params.append(int(selected_year))
    if category != "All":
        clauses.append("category = ?")
        params.append(category)
    where = " WHERE " + " AND ".join(clauses)

    baseline = query(
        f"SELECT category, SUM({revenue_col}) baseline FROM v_booking{where} GROUP BY category",
        params,
    )
    result = compute_price_scenario(baseline, price_change, demand_change)
    year_label = selected_year if selected_year != "All years" else "All-years"
    if not result.empty:
        baseline_total, scenario_total = result[["baseline", "scenario"]].sum()
        delta = (scenario_total / baseline_total - 1) if baseline_total else None
        columns = st.columns(2)
        columns[0].metric(f"{year_label} baseline revenue", f"{baseline_total:,.2f}")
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
            title=f"{year_label} baseline vs price scenario",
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
        f"Scenario uses {year_label} baseline, price change {price_change:+.0%}, and demand change {demand_change:+.0%}; "
        "costs held fixed. Demand change is a user assumption, not estimated from the data."
    )
