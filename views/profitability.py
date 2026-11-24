"""Profitability page: compare category revenue with fleet maintenance costs."""
import plotly.express as px
import streamlit as st

from models import query
from serializers import profitability as serialize_profitability
from views.common import show, sidebar_list


def render(revenue_col):
    years = query("SELECT DISTINCT year FROM v_booking ORDER BY year").year.tolist()
    year = sidebar_list("Year", ["All years"] + [str(value) for value in years])
    condition, params = ("", []) if year == "All years" else (" WHERE year = ?", [int(year)])
    revenue = query(
        f"SELECT category, SUM({revenue_col}) revenue FROM v_booking{condition}"
        + (" AND " if condition else " WHERE ")
        + f"{revenue_col} IS NOT NULL GROUP BY category", params,
    )
    costs = query(f"SELECT category, SUM(cost) cost FROM v_costs{condition} GROUP BY category", params)
    df = serialize_profitability(revenue, costs)
    fig = px.bar(df, x="category", y=["revenue", "cost", "profit"], barmode="group",
                 title="Revenue, maintenance cost and profit") if not df.empty else None
    insight = f"Highest revenue category: {df.sort_values('revenue', ascending=False).iloc[0].category}" if not df.empty else ""
    show(df, "Profitability by category", fig, insight)
    if revenue_col == "recorded_revenue":
        st.warning("Maintenance costs cover the whole fleet while recorded revenue covers paid bookings only. Profit is understated; use Estimated for broader coverage.")
