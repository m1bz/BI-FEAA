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
        f"SELECT category, COUNT(*) bookings, COUNT({revenue_col}) bookings_with_revenue, "
        f"COALESCE(SUM({revenue_col}), 0) revenue FROM v_booking{condition} GROUP BY category",
        params,
    )
    costs = query(f"SELECT category, SUM(cost) cost FROM v_costs{condition} GROUP BY category", params)
    ranked = serialize_profitability(revenue, costs).sort_values("profit", ascending=False)
    df = ranked.rename(columns={"cost": "Maintenance cost", "profit": "Revenue less maintenance",
                                "result_per_booking": "Result per booking", "margin_pct": "Margin (%)"})
    fig = px.bar(df, x="category", y=["revenue", "Maintenance cost", "Revenue less maintenance"],
                 barmode="group", title="Revenue and maintenance by category") if not df.empty else None
    insight = ""
    if not ranked.empty:
        best, worst = ranked.iloc[0], ranked.iloc[-1]
        insight = (f"Highest result after maintenance is {best.category} ({best.profit:,.2f}). "
                   f"Lowest is {worst.category} ({worst.profit:,.2f}).")
    show(df, "Profitability by category", fig, insight)
    st.caption("Result after recorded fleet maintenance. Other operating costs are outside this calculation.")
    if revenue_col == "recorded_revenue":
        st.warning("Recorded amounts cover bookings with a payment record. Maintenance covers the whole fleet.")
