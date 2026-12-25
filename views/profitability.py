"""Profitability page: compare category revenue with fleet maintenance costs."""
import plotly.express as px
import streamlit as st

from models import booking_payment_coverage, query
from views.common import show, sidebar_list


def compute_profitability(revenue, costs):
    """Compare category revenue with recorded maintenance costs."""
    result = revenue.merge(costs, on="category", how="left").fillna({"cost": 0})
    result["profit"] = result.revenue - result.cost
    result["margin_pct"] = (100 * result.profit / result.revenue).round(2).where(result.revenue.ne(0))
    result["result_per_booking"] = result.profit / result.bookings
    return result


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
    ranked = compute_profitability(revenue, costs).sort_values("profit", ascending=False)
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
        _, _, pct = booking_payment_coverage()
        st.warning(
            f"Recorded amounts cover bookings with a payment record ({pct:.1f}% of all bookings). "
            "Maintenance covers the whole fleet."
        )
