"""Shape query results into the tabular data shown by dashboard pages.

These are presentation serializers for pandas results, not REST serializers:
the app has no HTTP API and Streamlit renders DataFrames directly.
"""
import pandas as pd


def profitability(revenue, costs):
    """Compare category revenue with recorded maintenance costs."""
    result = revenue.merge(costs, on="category", how="left").fillna({"cost": 0})
    result["profit"] = result.revenue - result.cost
    result["margin_pct"] = (100 * result.profit / result.revenue).round(2).where(result.revenue.ne(0))
    result["result_per_booking"] = result.profit / result.bookings
    return result


def forecast(months, values, band):
    """Serialize forecast values and their symmetric 95% interval as a table."""
    return pd.DataFrame({
        "month": months,
        "forecast_revenue": values,
        "lower_95": [value - band for value in values],
        "upper_95": [value + band for value in values],
    })


def price_scenario(baseline, price_change, demand_change):
    """Add scenario revenue and deltas using explicit price and demand changes."""
    result = baseline.copy()
    result["scenario"] = result.baseline * (1 + price_change) * (1 + demand_change)
    result["delta"] = result.scenario - result.baseline
    result["delta_pct"] = (100 * result.delta / result.baseline).where(result.baseline.ne(0))
    return result
