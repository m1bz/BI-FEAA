"""Streamlit entry point for the car rental decision support dashboard."""

import sqlite3
from pathlib import Path

import streamlit as st

from models import ensure_views
from urls import PAGES, render_page

# interesting needs more stuff 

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
        + (Path(__file__).parent / "frontend/assets/sidebar.css").read_text()
        + "</style>",
        unsafe_allow_html=True,
    )

    page_name = st.sidebar.radio(
        "Choose a view",
        list(PAGES),
        label_visibility="collapsed",
    )
    basis_choice = st.sidebar.segmented_control(
        "Revenue basis",
        ["Recorded", "Estimated"],
        default="Recorded",
    )
    revenue_col = "recorded_revenue" if basis_choice == "Recorded" else "est_revenue"
    basis_label = "Recorded payments" if basis_choice == "Recorded" else "Estimated"
    coverage = (
        "paid bookings only (35% of bookings)"
        if basis_choice == "Recorded"
        else "all bookings; rate-based estimate"
    )
    st.caption(f"Revenue basis: {basis_label} — {coverage}.")
    render_page(page_name, revenue_col)


if __name__ == "__main__":
    main()
