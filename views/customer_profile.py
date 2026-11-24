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

    profile_source = "v_customer_profile p JOIN v_booking b USING(customer_id)" if has_demographics else "v_booking b"
    field = f"p.{field_name}" if has_demographics else f"b.{field_name}"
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
    group_key, option_key, chart_key = f"profile_group_{field_name}", f"profile_options_{field_name}", f"profile_chart_{field_name}"
    st.session_state[option_key] = groups
    st.sidebar.markdown("**Select a group**")
    subgroup = st.sidebar.radio("Select a group", ["All"] + groups, key=group_key, label_visibility="collapsed")
    st.subheader(f"Customer profile: {dimension}")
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
    totals["share_pct"] = (100 * totals.bookings / totals.bookings.sum()).round(2)
    composition = df.pivot(index="profile", columns="category", values="bookings").fillna(0).reset_index()
    fig = px.bar(composition, x="profile", y=[column for column in composition.columns if column != "profile"],
                 barmode="stack", title=f"Bookings by {dimension} and car category",
                 labels={"value": "Bookings", "profile": dimension})
    fig.update_layout(yaxis={"title": "Number of bookings"}, legend={"title": "Car category", "orientation": "v", "yanchor": "middle", "y": 0.5, "xanchor": "left", "x": 1.02}, margin={"r": 150}, clickmode="event+select")
    st.dataframe(df, use_container_width=True, hide_index=True)
    st.plotly_chart(fig, use_container_width=True, key=chart_key,
                    on_select=lambda: sync_profile_group(chart_key, group_key, option_key), selection_mode="points")
    st.caption("Bar height is the actual booking total for the group; each colored segment is the actual count for that car category. Select a bar to inspect its models.")
    top_group = totals.sort_values("bookings", ascending=False).iloc[0]
    st.caption(f"Insight: {top_group.profile} has the most bookings ({int(top_group.bookings):,}).")
