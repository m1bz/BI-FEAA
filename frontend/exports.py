"""Streamlit export presentation. Each analysis section reruns independently."""

import hashlib
import plotly.express as px
import streamlit as st
from services.exports import (
    analysis,
    filter_options,
    data_version,
    score_states,
    prediction,
    workbook_tables,
)
from services.workbook import build_excel_workbook
from frontend.maps import make_state_map, build_map_html


def display_table(frame):
    labels = {
        "average_revenue_per_booking": "Revenue per all bookings",
        "paid_share_pct": "Bookings with payment (%)",
        "share_pct": "Booking share (%)",
        "revenue_share_pct": "Revenue share (%)",
        "lower_95": "Lower indicative bound",
        "upper_95": "Upper indicative bound",
    }
    display = frame.rename(
        columns=lambda column: labels.get(column, column.replace("_", " ").title())
    )
    st.dataframe(display, hide_index=True, use_container_width=True)


@st.fragment
def scores_section(base, token):
    st.subheader("State comparison")
    st.caption(
        "Relative score within the filtered states. Each measure is scaled from 0 to 100; this is not profit or an absolute performance rating."
    )
    cols = st.columns(3)
    weights = [
        cols[0].slider("Booking weight", 0, 100, 40, 5),
        cols[1].slider("Revenue weight", 0, 100, 40, 5),
        cols[2].slider("Payment coverage weight", 0, 100, 20, 5),
    ]
    low = st.number_input("Low score threshold", 0, 99, 40)
    high = st.number_input("High score threshold", 1, 100, 70)
    if sum(weights) == 0 or low >= high:
        st.error(
            "Choose a positive total weight and a high threshold greater than the low threshold."
        )
        st.session_state["export_scores"] = None
        return
    scores, _, _ = score_states(base["states"], *weights, low, high)
    st.session_state["export_scores"] = (token, scores, weights, low, high)
    display_table(scores)


@st.fragment
def forecast_section(base, token):
    st.subheader("Revenue forecast")
    method = st.selectbox(
        "Forecast method", ["Seasonal", "Linear trend", "Average growth"]
    )
    horizon = st.slider("Forecast horizon (months)", 1, 24, 12)
    monthly = base["forecast_history"][["month", "revenue"]]
    forecast = prediction(monthly, method, horizon)
    st.session_state["export_prediction"] = (token, forecast, method, horizon)
    st.caption(
        "Partial boundary months are excluded. Missing months within the selected full-month range count as zero. Bounds reflect historical monthly variation, not a calibrated confidence interval. Negative forecasts are possible."
    )
    display_table(forecast)
    if not forecast.empty:
        chart = monthly.merge(
            forecast[["month", "forecast_revenue"]], on="month", how="outer"
        )
        st.plotly_chart(
            px.line(chart, x="month", y=["revenue", "forecast_revenue"]),
            use_container_width=True,
        )
    else:
        st.info("Select at least one complete calendar month to produce a forecast.")
    if not forecast.empty and (forecast.forecast_revenue < 0).any():
        st.warning(
            "This mathematical forecast includes negative revenue; review the method and horizon before using it for planning."
        )


@st.fragment
def maps_section(base):
    st.subheader("Geographic report")
    metric = st.selectbox("Map metric", ["Bookings", "Revenue"])
    show_markers = st.checkbox("Show state markers", value=False)
    state_map = make_state_map(base["states"], metric.lower(), show_markers)
    st.plotly_chart(state_map, use_container_width=True)
    if show_markers:
        st.caption("Larger circles indicate higher values. Positions are approximate state centers.")
    map_settings = (metric, show_markers)
    if st.session_state.get("export_map_settings") != map_settings:
        st.session_state.pop("map_download", None)
        st.session_state["export_map_settings"] = map_settings
    if st.button("Prepare map download"):
        st.session_state["map_download"] = build_map_html(
            state_map, base["payments"], metric, base["states"]
        )
    # Fragment-scoped download avoids a full application rerun in Streamlit 1.41.
    if "map_download" in st.session_state:
        st.download_button(
            "Download map HTML",
            st.session_state["map_download"],
            "car_rental_maps.html",
            "text/html",
        )


@st.fragment
def workbook_section(base, filters, version, revenue_col, token):
    st.subheader("Excel report")
    detail = st.checkbox("Include individual booking detail (larger file)", value=False)
    if st.button("Prepare Excel download", type="primary"):
        score = st.session_state.get("export_scores")
        pred = st.session_state.get("export_prediction")
        if not score or not pred or score[0] != token or pred[0] != token:
            st.error("Correct the analysis settings before preparing the workbook.")
            return
        _, scores, weights, low, high = score
        _, forecast, method, horizon = pred
        settings = {
            "Revenue basis": (
                "Recorded payments"
                if revenue_col == "recorded_revenue"
                else "Estimated"
            ),
            "Pickup date range": f"{filters[0]} to {filters[1]}",
            "States": ", ".join(filters[2]) or "All",
            "Branches": str(filters[3]) if filters[3] else "All",
            "Categories": ", ".join(filters[4]) or "All",
            "City/branch search": filters[5] or "None",
            "Forecast method": method,
            "Forecast horizon": horizon,
            "Normalized weights (bookings, revenue, coverage)": ", ".join(
                f"{100*w/sum(weights):.1f}%" for w in weights
            ),
            "Low / high thresholds": f"{low} / {high}",
            "Average denominator": "All filtered bookings, including bookings without recorded payments",
            "Forecast history": "Full months only; missing months filled with zero",
            "Score interpretation": "Relative to filtered states; not profitability",
            "Currency": "Not specified by the source dataset",
        }
        with st.spinner("Writing Excel report…"):
            tables = workbook_tables(
                base, scores, forecast, settings, filters, version, detail
            )
            st.session_state["excel_download"] = build_excel_workbook(tables, low, high)
        st.session_state["excel_snapshot"] = (
            method,
            horizon,
            tuple(weights),
            low,
            high,
            detail,
        )
    if "excel_download" in st.session_state:
        st.caption(
            "Download is a snapshot of the settings at preparation time. Prepare again to include later changes."
        )
        st.download_button(
            "Download Excel report",
            st.session_state["excel_download"],
            "car_rental_export.xlsx",
            "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
        )


def render(revenue_col):
    st.subheader("Exports")
    version = data_version()
    minimum, maximum, locations, categories = filter_options(version)
    with st.sidebar.form("export_filters"):
        dates = st.date_input(
            "Pickup dates",
            (minimum, maximum),
            min_value=minimum,
            max_value=maximum,
        )
        states = st.multiselect("Pickup states", sorted(locations.state.unique()))
        labels = {
            f"{r.state} / {r.city} / {r.branch}": (r.city, r.branch)
            for r in locations.itertuples()
        }
        branches = st.multiselect("Pickup branches", list(labels))
        cats = st.multiselect("Categories", categories)
        search = st.text_input("City or branch contains")
        submitted = st.form_submit_button("Apply data filters")
    if submitted:
        if len(dates) != 2:
            st.error("Select both dates.")
            return
        st.session_state["active_export_filters"] = (
            dates[0],
            dates[1],
            tuple(states),
            tuple(labels[b] for b in branches),
            tuple(cats),
            search,
        )
    filters = st.session_state.get("active_export_filters")
    if filters is None:
        st.info("Apply the data filters to view the analysis.")
        return
    token = hashlib.sha256(repr((filters, revenue_col, version)).encode()).hexdigest()
    if st.session_state.get("export_data_token") != token:
        for key in [
            "excel_download",
            "map_download",
            "export_scores",
            "export_prediction",
        ]:
            st.session_state.pop(key, None)
        st.session_state["export_data_token"] = token
    base = analysis(filters, revenue_col, version)
    if not base["bookings"]:
        st.info("No bookings match the selected filters.")
        return
    cols = st.columns(3)
    cols[0].metric("Bookings", f"{base['bookings']:,}")
    cols[1].metric("Revenue", f"{base['revenue']:,.2f}")
    cols[2].metric(
        "Bookings with payment", f"{100*base['paid_bookings']/base['bookings']:.1f}%"
    )
    st.caption(
        "Revenue is in source units; currency is unspecified. Recorded payment coverage is not a collection rate."
    )
    display_table(base["categories"])
    scores_section(base, token)
    forecast_section(base, token)
    maps_section(base)
    workbook_section(base, filters, version, revenue_col, token)
