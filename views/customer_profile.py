"""Customer profile page with group selection and model-level drill-down."""
import plotly.express as px
import streamlit as st

from models import query
from views.common import clear_profile_group, sync_profile_group


def render(_revenue_col):
    has_demographics = not query("SELECT name FROM sqlite_master WHERE type='table' AND name='customer_demographics'").empty
    unavailable = "not available in dataset"
    choices = ["Age band", "Membership"]
    if has_demographics:
        choices += ["Income band (GENERATED)", "Education (GENERATED)", "Marital status (GENERATED)"]
    else:
        choices += [f"Income band — {unavailable}", f"Education — {unavailable}", f"Marital status — {unavailable}"]
    st.sidebar.markdown("**Profile dimension**")
    dimension = st.sidebar.radio("Profile dimension", choices, label_visibility="collapsed", key="filter_Profile dimension")
    field_names = {"Age band": "age_band", "Membership": "membership_tier",
                   "Income band (GENERATED)": "income_band", "Education (GENERATED)": "education",
                   "Marital status (GENERATED)": "marital_status"}
    field_name = field_names.get(dimension)
    if not field_name:
        st.info("This demographic field is not present in the supplied dataset.")
        return

    generated = field_name in {"income_band", "education", "marital_status"}
    profile_source = "v_customer_profile p JOIN v_booking b USING(customer_id)" if generated else "v_booking b"
    field = f"p.{field_name}" if generated else f"b.{field_name}"
    sql = (f"SELECT {field} profile, b.category, COUNT(*) bookings, "
           f"ROUND(100.0*COUNT(*)/SUM(COUNT(*)) OVER(PARTITION BY {field}),2) row_pct "
           f"FROM {profile_source} GROUP BY {field}, b.category ORDER BY {field}, b.category")
    df = query(sql)
    if df.empty:
        st.info("No data for this filter")
        return
    groups = df.profile.drop_duplicates().tolist()
    if field_name == "income_band":
        order = {"<30k": 0, "30-60k": 1, "60-100k": 2, "100k+": 3}
        groups.sort(key=lambda value: order.get(value, 99))
    if field_name == "age_band":
        order = ["Under 18", "18-29", "30-39", "40-49", "50-59", "60+", "Unknown"]
        groups = [band for band in order if band in groups]
    group_key, option_key, chart_key = f"profile_group_{field_name}", f"profile_options_{field_name}", f"profile_chart_{field_name}"
    st.session_state[option_key] = groups
    st.sidebar.markdown("**Select a group**")
    subgroup = st.sidebar.radio("Select a group", ["All"] + groups, key=group_key, label_visibility="collapsed")
    st.subheader(f"Customer profile: {dimension}")
    if field_name == "age_band":
        st.caption("Age is measured on the scheduled pickup date.")
    if subgroup != "All":
        st.subheader(f"Categories and models for {subgroup}")
        st.button("← All profile groups", on_click=clear_profile_group, args=(group_key,))
        detail_sql = (f"SELECT b.category, b.model, COUNT(*) bookings, "
                      f"ROUND(100.0*COUNT(*)/(SELECT COUNT(*) FROM {profile_source} WHERE {field} = ?),2) share_pct "
                      f"FROM {profile_source} WHERE {field} = ? GROUP BY b.category,b.model ORDER BY b.category,bookings DESC")
        detail = query(detail_sql, [subgroup, subgroup])
        st.dataframe(detail, use_container_width=True, hide_index=True)
        model_fig = px.bar(detail, x="model", y="bookings", color="category", title=f"Models rented by {subgroup}")
        model_fig.update_layout(legend={"title": "Car category", "orientation": "v", "yanchor": "middle", "y": 0.5, "xanchor": "left", "x": 1.02}, margin={"r": 150})
        st.plotly_chart(model_fig, use_container_width=True)
        if not detail.empty:
            top_model = detail.sort_values("bookings", ascending=False).iloc[0]
            st.caption(f"Insight: {top_model.model} ({top_model.category}) is the most booked model in this group, with {int(top_model.bookings):,} bookings.")
        return

    totals = df.groupby("profile", as_index=False).bookings.sum()
    composition = df.merge(totals.rename(columns={"bookings": "group_bookings"}), on="profile")
    composition["share"] = composition.bookings / composition.group_bookings
    fig = px.bar(
        composition, x="profile", y="share", color="category", barmode="stack",
        title=f"Category mix within each {dimension.lower()} group",
        labels={"share": "Share within group", "profile": dimension, "category": "Car category",
                "bookings": "Bookings", "group_bookings": "Bookings in group"},
        category_orders={"profile": groups},
        hover_data={"share": ":.1%", "bookings": ":,", "group_bookings": ":,"},
    )
    fig.update_yaxes(tickformat=".0%", range=[0, 1])
    fig.update_layout(clickmode="event+select")
    st.dataframe(
        composition.drop(columns="share"), use_container_width=True, hide_index=True,
        column_config={"row_pct": st.column_config.NumberColumn("Share within group", format="%.2f%%"),
                       "group_bookings": "Bookings in group"},
    )
    st.plotly_chart(fig, use_container_width=True, key=chart_key,
                    on_select=lambda: sync_profile_group(chart_key, group_key, option_key), selection_mode="points")
    st.caption("Each bar shows the category split within that group. Hover for counts or select a bar to see its models.")
    top_group = totals.sort_values("bookings", ascending=False).iloc[0]
    st.caption(f"Insight: {top_group.profile} has the most bookings ({int(top_group.bookings):,}).")
