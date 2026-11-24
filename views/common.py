"""Shared Streamlit helpers used across dashboard pages."""
import streamlit as st


def show(df, title, fig, insight):
    st.subheader(title)
    if df.empty:
        st.info("No data for this filter")
        return
    st.dataframe(df, use_container_width=True, hide_index=True)
    if fig is not None:
        st.plotly_chart(fig, use_container_width=True)
    st.caption("Insight: " + insight)


def sidebar_list(label, options, index=0):
    """Render a filter as the same always-visible selectable list as View."""
    st.sidebar.markdown(f"**{label}**")
    return st.sidebar.radio(
        label, options, index=index, key=f"filter_{label}",
        label_visibility="collapsed",
    )


def sync_rental_category(chart_key, category_key):
    """Copy a Plotly point selection into the persistent sidebar filter."""
    event = st.session_state.get(chart_key)
    if not event:
        return
    points = event.selection.get("points", [])
    if not points:
        return
    picked = points[0].get("label") or points[0].get("x")
    if picked in st.session_state.get("rental_category_options", []):
        st.session_state[category_key] = picked
        st.session_state["clicked_rental_category"] = picked


def clear_rental_category():
    st.session_state["clicked_rental_category"] = "All"
    st.session_state["category_widget_version"] = st.session_state.get("category_widget_version", 0) + 1
    st.session_state["rental_pie_version"] = st.session_state.get("rental_pie_version", 0) + 1


def sync_profile_group(chart_key, group_key, option_key):
    event = st.session_state.get(chart_key)
    if not event:
        return
    points = event.selection.get("points", [])
    if points and points[0].get("x") in st.session_state.get(option_key, []):
        st.session_state[group_key] = points[0].get("x")


def clear_profile_group(group_key):
    st.session_state[group_key] = "All"
