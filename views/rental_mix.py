"""Rental mix page: booking counts by category, with model drill-down."""
import plotly.express as px
import streamlit as st
from streamlit_plotly_events2 import plotly_events

from models import query
from views.common import clear_rental_category, sidebar_list, sync_rental_category


def render(_revenue_col):
    years = ["All"] + [str(year) for year in query("SELECT DISTINCT year FROM v_booking ORDER BY year").year.tolist()]
    year = sidebar_list("Year", years)
    categories = ["All"] + query("SELECT DISTINCT category FROM v_booking ORDER BY category").category.tolist()
    st.session_state["rental_category_options"] = categories[1:]
    category_version = st.session_state.get("category_widget_version", 0)
    category_default = st.session_state.get("clicked_rental_category", "All")
    category_index = categories.index(category_default) if category_default in categories else 0
    category_key = f"category_drill_{category_version}"
    st.sidebar.markdown("**Category drill-down**")
    category = st.sidebar.radio("Category drill-down", categories, index=category_index,
                                key=category_key, label_visibility="collapsed")
    active_category = category if category != "All" else None
    if active_category:
        st.caption(f"Drilling into **{active_category}**. The charts now show its models.")
        st.button("← All categories", on_click=clear_rental_category)

    clauses, params = [], []
    if year != "All":
        clauses.append("year = ?")
        params.append(int(year))
    if active_category:
        clauses.append("category = ?")
        params.append(active_category)
    where = " WHERE " + " AND ".join(clauses) if clauses else ""
    group = "model" if active_category else "category"
    sql = (f"SELECT {group}, COUNT(*) bookings, ROUND(100.0*COUNT(*)/"
           f"(SELECT COUNT(*) FROM v_booking{where}),2) share_pct "
           f"FROM v_booking{where} GROUP BY {group} ORDER BY bookings DESC")
    df = query(sql, params + params)
    if df.empty:
        st.subheader("Rental mix")
        st.info("No data for this filter")
        return

    st.subheader("Rental mix" if not active_category else f"Models in {active_category}")
    if active_category:
        st.caption(f"Each share is a percentage of bookings in {active_category} for the selected period.")
    st.dataframe(df, use_container_width=True, hide_index=True)
    bar = px.bar(df, x=group, y="bookings", title="Bookings by " + group)
    pie_colors = px.colors.qualitative.Plotly
    pie = px.pie(df, names=group, values="bookings", title="Booking share",
                 color_discrete_sequence=pie_colors)
    pie.update_traces(sort=False, marker={"colors": [pie_colors[i % len(pie_colors)] for i in range(len(df))]})
    pie.update_layout(paper_bgcolor="rgba(0,0,0,0)", plot_bgcolor="rgba(0,0,0,0)")
    bar.update_layout(clickmode="event+select")
    pie.update_layout(clickmode="event+select")
    bar_key, pie_key = f"rental_bar_{group}", f"rental_pie_{group}"
    st.plotly_chart(bar, use_container_width=True, key=bar_key,
                    on_select=lambda: sync_rental_category(bar_key, category_key), selection_mode="points")
    if not active_category:
        pie_version = st.session_state.get("rental_pie_version", 0)
        clicked = plotly_events(pie, click_event=True, select_event=False, hover_event=False,
                                key=f"{pie_key}_{pie_version}")
        if clicked:
            point_index = clicked[0].get("pointIndex", clicked[0].get("pointNumber"))
            picked = df.iloc[point_index][group] if isinstance(point_index, int) and 0 <= point_index < len(df) else None
            if picked in categories[1:]:
                st.session_state["clicked_rental_category"] = picked
                st.session_state["category_widget_version"] = category_version + 1
                st.session_state["rental_pie_version"] = pie_version + 1
                st.rerun()
    else:
        st.plotly_chart(pie, use_container_width=True, key=pie_key)
    st.caption(f"Insight: Largest group: {df.iloc[0][group]} ({df.iloc[0]['share_pct']}%).")
