"""Streamlit entry point for the car rental decision support dashboard."""

from pathlib import Path
import sqlite3

import streamlit as st

from models import REVENUE_BASES, booking_payment_coverage, ensure_views
from views import (
    customer_profile,
    exports,
    price_impact,
    profitability,
    rental_mix,
    revenue_forecast,
)

PAGES = {
    "Rental mix": rental_mix.render,
    "Profitability": profitability.render,
    "Customer profile": customer_profile.render,
    "Revenue forecast": revenue_forecast.render,
    "Price impact": price_impact.render,
    "Exports": exports.render,
}


def main():
    st.set_page_config(page_title="Car Rental Analysis", layout="wide")
    st.title("Car Rental Decision Support")
    try:
        ensure_views()
    except (FileNotFoundError, sqlite3.Error) as exc:
        st.error(str(exc))
        st.stop()

    st.sidebar.markdown("**View**")
    st.sidebar.markdown(
        "<style>"
        + (Path(__file__).resolve().parent / "assets" / "sidebar.css").read_text()
        + "</style>",
        unsafe_allow_html=True,
    )

    page_name = st.sidebar.radio(
        "Choose a view",
        list(PAGES),
        label_visibility="collapsed",
    )
    revenue_keys = list(REVENUE_BASES)
    revenue_col = st.sidebar.selectbox(
        "Revenue basis",
        revenue_keys,
        format_func=lambda key: REVENUE_BASES[key]["label"],
    )
    basis_meta = REVENUE_BASES[revenue_col]
    if revenue_col == "recorded_revenue":
        paid, total, pct = booking_payment_coverage()
        coverage = f"paid bookings only ({pct:.1f}% of bookings; {paid:,} / {total:,})"
    else:
        coverage = basis_meta["description"]
    st.caption(f"Revenue basis: {basis_meta['label']} — {coverage}")
    PAGES[page_name](revenue_col)


if __name__ == "__main__":
    main()
