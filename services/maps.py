"""Build interactive HTML state maps and choropleth figures."""

from html import escape
from pathlib import Path
import re

import plotly.express as px
import plotly.graph_objects as go
import plotly.io as pio

TEMPLATE_PATH = Path(__file__).resolve().parent.parent / "assets" / "map.html"

STATE_CENTERS = {
    # Approximate state centers are used only to place proportional map markers.
    "AZ": (-111.9, 34.2),
    "CA": (-119.5, 36.5),
    "GA": (-83.4, 32.7),
    "IL": (-89.4, 40.0),
    "MA": (-71.8, 42.3),
    "NC": (-79.4, 35.5),
    "NY": (-75.5, 42.9),
    "TX": (-99.3, 31.0),
}

# Start with a visible blue so even the lowest observed value stands out
# against the pale background of states without data.
STATE_COLOR_SCALE = ["#6baed6", "#4292c6", "#2171b5", "#08519c", "#08306b"]


def make_state_map(states, metric, show_markers=False):
    """Create one US state map with optional size-scaled markers."""
    metric_label = "Bookings" if metric == "bookings" else "Revenue"
    choropleth = px.choropleth(
        states,
        locations="state",
        locationmode="USA-states",
        color=metric,
        scope="usa",
        color_continuous_scale=STATE_COLOR_SCALE,
        hover_data={"bookings": ":,", "revenue": ":,.2f", "state": True},
        labels={"state": "State", "bookings": "Bookings", "revenue": "Revenue"},
        title=f"{metric_label} by pickup state",
    )
    choropleth.update_traces(marker_line_color="#243b53", marker_line_width=1.2)
    choropleth.update_geos(
        showland=True, landcolor="#f2f4f7", subunitcolor="#a9b4c0",
    )
    choropleth.update_layout(height=560, margin={"l": 0, "r": 0, "t": 55, "b": 0})

    if show_markers:
        plotted = states[states.state.isin(STATE_CENTERS)].copy()
        plotted["longitude"] = plotted.state.map(lambda state: STATE_CENTERS[state][0])
        plotted["latitude"] = plotted.state.map(lambda state: STATE_CENTERS[state][1])
        maximum = float(plotted[metric].max()) if not plotted.empty else 0
        sizes = [9 + 34 * float(value) / maximum if maximum else 9 for value in plotted[metric]]
        choropleth.add_trace(go.Scattergeo(
            lon=plotted.longitude, lat=plotted.latitude, text=plotted.state,
            customdata=plotted[["bookings", "revenue"]].to_numpy(),
            marker={"size": sizes, "color": "#ffbf47", "line": {"color": "#16324f", "width": 1.5}, "opacity": 0.9},
            hovertemplate="<b>%{text}</b><br>Bookings: %{customdata[0]:,.0f}<br>Revenue: %{customdata[1]:,.2f}<extra></extra>",
            name="State values", showlegend=False,
        ))
    return choropleth


def build_map_html(state_map, payment_mix, metric_label, states, context=None):
    """Return an HTML report with embedded Plotly JS; geographic resources may require network access."""
    if payment_mix.empty:
        pie = go.Figure()
        pie.add_annotation(
            text="No recorded payments match the selected filters",
            x=0.5,
            y=0.5,
            showarrow=False,
        )
        pie.update_layout(title="Payment method mix", height=460)
    else:
        pie = px.pie(
            payment_mix,
            names="payment_method",
            values="transactions",
            title="Recorded transactions by payment method",
            hover_data={"amount": ":,.2f"},
        )
        pie.update_layout(height=460)
    chart_html = [
        pio.to_html(state_map, full_html=False, include_plotlyjs=True),
        pio.to_html(pie, full_html=False, include_plotlyjs=False),
    ]
    table_columns = [
        column
        for column in [
            "state",
            "bookings",
            "revenue",
            "average_revenue_per_booking",
            "paid_share_pct",
            "score",
            "score_band",
        ]
        if column in states.columns
    ]
    state_table = states.sort_values(
        "bookings" if metric_label == "Bookings" else "revenue", ascending=False,
    )[table_columns].rename(columns={
        "state": "Pickup state", "bookings": "Bookings",
        "paid_share_pct": "Bookings with payment (%)", "revenue": "Revenue",
        "average_revenue_per_booking": "Revenue per booking",
    }).to_html(
        index=False,
        classes="state-table",
        border=0,
        float_format=lambda value: f"{value:,.1f}",
    )
    template = TEMPLATE_PATH.read_text()
    replacements = dict(
        metric_label=escape(metric_label),
        filters="".join(
            f"<div><dt>{escape(label)}</dt><dd>{escape(value)}</dd></div>"
            for label, value in (context or {}).items()
        ),
        choropleth=chart_html[0],
        payments=chart_html[1],
        marker_note=("Markers use approximate state centers; larger circles indicate higher values."
                     if any(trace.type == "scattergeo" for trace in state_map.data) else ""),
        state_table=state_table,
    )
    return re.sub(r"\{\{(\w+)\}\}", lambda match: replacements[match[1]], template)
