"""Filtered report preview and downloadable Excel, map, and PDF reports."""

import plotly.express as px
import streamlit as st

from forecasting import (
    available_methods,
    backtest_description,
    forecast_backtest,
    prepare_monthly_series,
)
from services.exports import (
    analysis,
    category_findings,
    data_version,
    filter_options,
    prediction,
    report_filters,
    report_metrics,
    score_states,
    workbook_tables,
)
from services.maps import build_map_html, make_state_map
from services.pdf import build_pdf_report
from services.workbook import build_excel_workbook


def display_table(frame, confidence="95%"):
    bound_suffix = f"({confidence})" if confidence != "No band" else "(none)"
    labels = {
        "average_revenue_per_booking": "Revenue per booking",
        "paid_share_pct": "Bookings with payment (%)",
        "share_pct": "Booking share (%)",
        "revenue_share_pct": "Revenue share (%)",
        "lower_bound": f"Lower bound {bound_suffix}",
        "upper_bound": f"Upper bound {bound_suffix}",
    }
    config = {}
    for column in frame.columns:
        label = labels.get(column, column.replace("_", " ").title())
        if column.endswith("_pct"):
            config[column] = st.column_config.NumberColumn(label, format="%.1f%%")
        elif column in {"revenue", "average_revenue_per_booking", "forecast_revenue", "lower_bound", "upper_bound"}:
            config[column] = st.column_config.NumberColumn(label, format="%.2f")
        else:
            config[column] = label
    st.dataframe(frame, hide_index=True, use_container_width=True, column_config=config)


def choose_filters(minimum, maximum, locations, categories):
    dates = st.sidebar.date_input(
        "Pickup dates", (minimum, maximum), min_value=minimum, max_value=maximum,
    )
    states = st.sidebar.multiselect("Pickup states", sorted(locations.state.unique()))
    cats = st.sidebar.multiselect("Car categories", categories)
    with st.sidebar.expander("Advanced location filters"):
        options = locations[locations.state.isin(states)] if states else locations
        branches_by_label = {
            f"{r.state} / {r.city} / {r.branch}": (r.city, r.branch)
            for r in options.itertuples()
        }
        key = "export_branch_labels"
        valid_selections = [
            label for label in st.session_state.get(key, []) if label in branches_by_label
        ]
        if key in st.session_state:
            st.session_state[key] = valid_selections
        branches = st.multiselect("Pickup branches", list(branches_by_label), key=key)
        search = st.text_input("City or branch contains", max_chars=120)
    if st.sidebar.button("Apply data filters"):
        if len(dates) != 2:
            st.sidebar.error("Select both dates.")
        else:
            st.session_state["active_export_filters"] = (
                *dates, tuple(states), tuple(branches_by_label[b] for b in branches),
                tuple(cats), search.strip(),
            )
    return st.session_state.get("active_export_filters", (minimum, maximum, (), (), (), ""))


def summary_section(base):
    metrics = report_metrics(base)
    cols = st.columns(3)
    cols[0].metric("Bookings", f"{metrics['bookings']:,}")
    cols[1].metric("Revenue", f"{metrics['revenue']:,.2f}")
    cols[2].metric("Revenue per booking", f"{metrics['average_revenue_per_booking']:,.2f}")
    st.caption(
        f"{metrics['paid_share_pct']:.1f}% of bookings have a payment record. "
        "Revenue is in source units. The average includes all filtered bookings."
    )
    categories = base["categories"].sort_values("bookings", ascending=False)
    for finding in category_findings(categories):
        st.write(finding)
    st.plotly_chart(
        px.bar(categories, x="category", y="bookings", title="Bookings by category",
               labels={"category": "Category", "bookings": "Bookings"}),
        use_container_width=True,
    )
    display_table(categories[["category", "bookings", "share_pct", "revenue", "average_revenue_per_booking"]])


def state_comparison(states):
    ranked = states.sort_values("bookings", ascending=False)
    st.subheader("States in the selection")
    with st.expander("Advanced state scoring"):
        if len(states) < 2:
            st.caption("Select at least two states to compare them with a relative score.")
        elif st.checkbox("Include relative state scores"):
            st.caption(
                "Scores use the states in the current selection. Each measure is scaled to 0–100. "
                "Payment coverage measures the presence of records."
            )
            cols = st.columns(3)
            weights = (
                cols[0].slider("Booking weight", 0, 100, 40, 5),
                cols[1].slider("Revenue weight", 0, 100, 40, 5),
                cols[2].slider("Payment coverage weight", 0, 100, 20, 5),
            )
            low = st.number_input("Low score threshold", 0, 99, 40)
            high = st.number_input("High score threshold", 1, 100, 70)
            if sum(weights) == 0 or low >= high:
                st.error("Choose a positive total weight and a high threshold above the low threshold.")
                display_table(ranked)
                return ranked, None
            ranked, _, _ = score_states(states, *weights, low, high)
            display_table(ranked)
            return ranked, (weights, low, high)
    display_table(ranked)
    return ranked, ()


def forecast_section(monthly):
    col1, col2, col3 = st.columns([2, 2, 1.5])
    method = col1.selectbox("Forecast method", available_methods(len(monthly)), disabled=monthly.empty)
    horizon = col2.slider("Forecast horizon (months)", 1, 24, 12, disabled=monthly.empty)
    confidence_options = ["80%", "90%", "95%", "99%", "No band"]
    confidence = col3.selectbox(
        "Confidence band",
        confidence_options,
        index=confidence_options.index("95%"),
        disabled=monthly.empty,
    )
    scale_with_horizon = st.checkbox(
        "Scale band with horizon (√h)",
        value=True,
        disabled=monthly.empty or confidence == "No band",
    )

    forecast = prediction(
        monthly,
        method,
        horizon,
        confidence=confidence,
        scale_with_horizon=scale_with_horizon,
    )
    if forecast.empty:
        st.info("Select at least one complete calendar month to produce a forecast.")
        return forecast, method, horizon, "No complete months in the selected interval.", confidence, scale_with_horizon

    validation = backtest_description(forecast_backtest(prepare_monthly_series(monthly), method))
    st.write(validation)
    st.caption(
        "Partial boundary months are excluded. Missing full months count as zero. "
        "Bounds show indicative historical variation."
    )
    chart = monthly.rename(columns={"revenue": "Historical revenue"}).merge(
        forecast[["month", "forecast_revenue"]].rename(columns={"forecast_revenue": "Forecast revenue"}),
        on="month", how="outer",
    )
    fig = px.line(
        chart, x="month", y=["Historical revenue", "Forecast revenue"],
        labels={"month": "Month", "value": "Revenue", "variable": "Series"},
    )
    if confidence != "No band":
        fig.add_scatter(
            x=forecast.month,
            y=forecast.upper_bound,
            mode="lines",
            line={"width": 0},
            showlegend=False,
            hoverinfo="skip",
        )
        fig.add_scatter(
            x=forecast.month,
            y=forecast.lower_bound,
            mode="lines",
            line={"width": 0},
            fill="tonexty",
            fillcolor="rgba(99,110,250,0.16)",
            name=f"{confidence} indicative band",
        )
    st.plotly_chart(fig, use_container_width=True)

    display_df = forecast[["month", "forecast_revenue"]] if confidence == "No band" else forecast
    display_table(display_df, confidence=confidence)
    if (forecast.forecast_revenue < 0).any():
        st.warning("The selected model produced negative revenue in some months.")
    return forecast, method, horizon, validation, confidence, scale_with_horizon


@st.fragment
def maps_section(base, context, data_key):
    metric = st.selectbox("Map metric", ["Bookings", "Revenue"])
    show_markers = st.checkbox("Show state markers", value=False)
    state_map = make_state_map(base["states"], metric.lower(), show_markers)
    st.plotly_chart(state_map, use_container_width=True)
    if show_markers:
        st.caption("Larger circles indicate higher values. Positions are approximate state centers.")
    key = (data_key, metric, show_markers)
    if st.button("Prepare map download"):
        st.session_state["map_download"] = (
            key, build_map_html(state_map, base["payments"], metric, base["states"], context),
        )
    snapshot = st.session_state.get("map_download")
    if snapshot and snapshot[0] == key:
        st.download_button("Download map HTML", snapshot[1], "car_rental_maps.html", "text/html")


@st.fragment
def downloads_section(base, filters, version, context, data_key, states, score_config, forecast_info):
    forecast, method, horizon, validation, confidence, scale_with_horizon = forecast_info
    forecast_key = (data_key, method, horizon, confidence, scale_with_horizon)
    st.subheader("Excel report")
    detail = st.checkbox("Include individual booking detail (larger file)", value=False)
    excel_key = (forecast_key, score_config, detail)
    if st.button("Prepare Excel download", type="primary"):
        if score_config is None:
            st.error("Correct the advanced state scoring settings before preparing the workbook.")
        else:
            settings = {
                **context,
                "Forecast method": method if not forecast.empty else "Unavailable",
                "Forecast horizon": horizon if not forecast.empty else 0,
                "Forecast confidence band": confidence if not forecast.empty else "Unavailable",
                "Horizon uncertainty scaling": (
                    "Yes (sqrt(h))" if scale_with_horizon else "No (constant)"
                ) if confidence != "No band" else "Not applicable",
                "Historical forecast error": validation,
                "Forecast history": "Full months only. Missing months count as zero.",
                "Currency": "Source units. The dataset does not specify a currency.",
            }
            low = high = None
            if score_config:
                weights, low, high = score_config
                settings.update({
                    "Normalized weights (bookings, revenue, coverage)": ", ".join(
                        f"{100 * w / sum(weights):.1f}%" for w in weights
                    ),
                    "Low / high thresholds": f"{low} / {high}",
                    "Score interpretation": "Relative to the states in this selection.",
                })
            with st.spinner("Writing Excel report…"):
                tables = workbook_tables(base, states, forecast, settings, filters, version, detail)
                st.session_state["excel_download"] = (
                    excel_key, build_excel_workbook(tables, low, high, confidence=confidence),
                )
    excel = st.session_state.get("excel_download")
    if excel and excel[0] == excel_key:
        st.download_button(
            "Download Excel report", excel[1], "car_rental_export.xlsx",
            "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
        )

    st.subheader("PDF summary")
    st.caption("A printable overview of the selection, key metrics, category mix and revenue outlook.")
    if st.button("Prepare PDF download"):
        st.session_state["pdf_download"] = (
            forecast_key, build_pdf_report(base, context, forecast, method, validation, confidence=confidence),
        )
    pdf = st.session_state.get("pdf_download")
    if pdf and pdf[0] == forecast_key:
        st.download_button("Download PDF summary", pdf[1], "car_rental_summary.pdf", "application/pdf")


def render(revenue_col):
    st.subheader("Exports")
    version = data_version()
    filters = choose_filters(*filter_options(version))
    context = report_filters(filters, revenue_col)
    data_key = (filters, revenue_col, version)
    if st.session_state.get("export_data_token") != data_key:
        for key in ("excel_download", "map_download", "pdf_download"):
            st.session_state.pop(key, None)
        st.session_state["export_data_token"] = data_key

    st.caption("Applied selection · " + " · ".join([
        context["Pickup dates"], context["Revenue basis"],
        f"States: {context['Pickup states']}", f"Categories: {context['Categories']}",
    ]))
    if filters[3] or filters[5]:
        st.caption(
            f"Pickup branches: {context['Pickup branches']} · "
            f"City/branch search: {context['City/branch search']}"
        )
    base = analysis(filters, revenue_col, version)
    if not base["bookings"]:
        st.info("No bookings match the applied filters.")
        return

    summary, forecast, geography, download = st.tabs(["Summary", "Forecast", "Map and states", "Downloads"])
    with summary:
        summary_section(base)
    with forecast:
        forecast_info = forecast_section(base["forecast_history"])
    with geography:
        maps_section(base, context, data_key)
        states, score_config = state_comparison(base["states"])
    with download:
        downloads_section(base, filters, version, context, data_key, states, score_config, forecast_info)
