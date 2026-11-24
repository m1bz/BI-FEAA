"""Streamlit's equivalent of a URL configuration: dashboard page registry."""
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


def render_page(name, revenue_col):
    """Resolve the selected dashboard page and pass its shared revenue basis."""
    PAGES[name](revenue_col)
