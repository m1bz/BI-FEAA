"""Export data and calculations; no Streamlit rendering calls."""

import pandas as pd
import streamlit as st

from forecasting import forecast_monthly, full_month_history, prepare_monthly_series
from models import DB_PATH, REVENUE_BASES, query


def where_for_export(start_date, end_date, states, branches, categories, search):
    clauses = ["b.pickup_date BETWEEN ? AND ?"]
    params = [start_date.isoformat(), end_date.isoformat()]
    if states:
        clauses.append("b.pickup_state IN (" + ",".join("?" for _ in states) + ")")
        params.extend(states)
    if branches:
        branch_clauses = []
        for city, branch in branches:
            branch_clauses.append("(b.pickup_city = ? AND b.pickup_branch = ?)")
            params.extend([city, branch])
        clauses.append("(" + " OR ".join(branch_clauses) + ")")
    if categories:
        clauses.append("b.category IN (" + ",".join("?" for _ in categories) + ")")
        params.extend(categories)
    if search.strip():
        clauses.append("(instr(lower(b.pickup_city), lower(?)) > 0 "
                       "OR instr(lower(b.pickup_branch), lower(?)) > 0)")
        term = search.strip()
        params.extend([term, term])
    return " WHERE " + " AND ".join(clauses), params


def score_states(states, weight_bookings, weight_revenue, weight_paid_share, low, high):
    result = states.copy()
    weights = [weight_bookings, weight_revenue, weight_paid_share]
    total_weight = sum(weights)
    if total_weight <= 0 or any(weight < 0 for weight in weights):
        raise ValueError("Score weights must be nonnegative with a positive total")
    if not 0 <= low < high <= 100:
        raise ValueError("Score thresholds must satisfy 0 <= low < high <= 100")
    metrics = ["bookings", "revenue", "paid_share_pct"]
    normalized = []
    for metric in metrics:
        series = result[metric].astype(float)
        minimum, maximum = series.min(), series.max()
        if maximum == minimum:
            score = pd.Series(50.0 if maximum > 0 else 0.0, index=result.index)
        else:
            score = (series - minimum) * 100 / (maximum - minimum)
        normalized.append(score)
    result["score"] = (
        sum(score * weight for score, weight in zip(normalized, weights)) / total_weight
    )
    result["score"] = result.score.round(1)
    result["score_band"] = result.score.map(
        lambda score: "Low" if score < low else "High" if score >= high else "Medium"
    )
    return result.sort_values("score", ascending=False), weights, total_weight


def data_version():
    return DB_PATH.stat().st_mtime_ns


@st.cache_data(show_spinner=False, max_entries=8)
def load_bookings(filters, version):
    """One filtered scan, cached independently of forecast/map/score settings."""
    where, params = where_for_export(*filters)
    revenue_cols = ", ".join(f"b.{col}" for col in REVENUE_BASES)
    return query(
        "SELECT b.booking_id, b.pickup_date, b.month, b.pickup_state state, "
        "b.pickup_city city, b.pickup_branch branch, b.category, b.model, b.days, "
        f"{revenue_cols}, pm.name payment_method "
        "FROM v_booking b LEFT JOIN payments p ON p.booking_id=b.booking_id "
        "LEFT JOIN payment_methods pm ON pm.id=p.payment_method_id"
        + where
        + " ORDER BY b.pickup_date,b.booking_id",
        params,
        version=version,
    )


@st.cache_data(show_spinner=False, max_entries=16)
def analysis(filters, revenue_col, version):
    if revenue_col not in REVENUE_BASES:
        raise ValueError(f"Unknown revenue basis: {revenue_col}")
    data = load_bookings(filters, version).copy()
    data["revenue"] = data[revenue_col].fillna(0)
    data["paid"] = data.recorded_revenue.notna().astype(int)

    def aggregate(field):
        frame = data.groupby(field, as_index=False).agg(
            bookings=("booking_id", "size"),
            paid_bookings=("paid", "sum"),
            revenue=("revenue", "sum"),
        )
        frame["average_revenue_per_booking"] = frame.revenue / frame.bookings
        frame["paid_share_pct"] = 100 * frame.paid_bookings / frame.bookings
        return frame

    monthly = aggregate("month")
    categories = aggregate("category")
    states = aggregate("state")
    categories["share_pct"] = 100 * categories.bookings / len(data) if len(data) else 0
    states["revenue_share_pct"] = (
        100 * states.revenue / data.revenue.sum() if data.revenue.sum() else 0
    )
    payments = (
        data[data.paid.eq(1)]
        .groupby("payment_method", as_index=False)
        .agg(transactions=("booking_id", "size"), amount=("recorded_revenue", "sum"))
    )
    forecast_history = full_month_history(monthly[["month", "revenue"]], *filters[:2])
    return dict(
        forecast_history=forecast_history,
        monthly=monthly,
        categories=categories,
        states=states,
        payments=payments,
        bookings=len(data),
        paid_bookings=int(data.paid.sum()),
        revenue=float(data.revenue.sum()),
    )


@st.cache_data(show_spinner=False, max_entries=32)
def prediction(monthly, method, horizon, confidence="95%", scale_with_horizon=True):
    if monthly.empty:
        return pd.DataFrame(
            columns=["month", "forecast_revenue", "lower_bound", "upper_bound"]
        )
    return forecast_monthly(
        prepare_monthly_series(monthly),
        horizon,
        method,
        confidence=confidence,
        scale_with_horizon=scale_with_horizon,
    )


def report_metrics(base):
    total = base["bookings"]
    return {
        "bookings": total,
        "paid_bookings": base["paid_bookings"],
        "revenue": base["revenue"],
        "average_revenue_per_booking": base["revenue"] / total if total else 0,
        "paid_share_pct": 100 * base["paid_bookings"] / total if total else 0,
    }


def report_filters(filters, revenue_col):
    start, end, states, branches, categories, search = filters
    basis_label = REVENUE_BASES[revenue_col]["label"]
    return {
        "Pickup dates": f"{start} to {end}",
        "Revenue basis": basis_label,
        "Pickup states": ", ".join(states) or "All",
        "Categories": ", ".join(categories) or "All",
        "Pickup branches": ", ".join(f"{city} / {branch}" for city, branch in branches) or "All",
        "City/branch search": search or "None",
    }


def category_findings(categories):
    if categories.empty:
        return []
    volume = categories.sort_values(["bookings", "category"], ascending=[False, True]).iloc[0]
    revenue = categories.sort_values(["revenue", "category"], ascending=[False, True]).iloc[0]
    findings = [f"{volume.category} leads by volume with {volume.bookings:,} bookings ({volume.share_pct:.1f}%)."]
    if revenue.revenue > 0:
        findings.append(f"{revenue.category} leads by revenue with {revenue.revenue:,.2f} in source units.")
    return findings


def workbook_tables(base, scores, forecast, settings, filters, version, include_detail):
    summary = pd.DataFrame([report_metrics(base)])
    history = base["forecast_history"][["month", "revenue"]].rename(
        columns={"revenue": "actual_revenue"}
    )
    forecast_sheet = history.merge(forecast, on="month", how="outer").sort_values(
        "month"
    )
    tables = dict(
        summary=summary,
        monthly=base["monthly"],
        categories=base["categories"].sort_values("bookings", ascending=False),
        states=scores,
        payments=base["payments"],
        forecast=forecast_sheet,
        settings=pd.DataFrame(list(settings.items()), columns=["Setting", "Value"]),
    )
    if include_detail:
        detail = load_bookings(filters, version).drop(
            columns=["month", "payment_method"]
        )
        tables["detail"] = detail
    return tables


@st.cache_data(show_spinner=False, max_entries=2)
def filter_options(version):
    """Return lookup data for the frontend's filter controls."""
    bounds = query(
        "SELECT MIN(pickup_date) lo, MAX(pickup_date) hi FROM v_booking",
        version=version,
    ).iloc[0]
    locations = query(
        "SELECT DISTINCT pickup_state state,pickup_city city,pickup_branch branch FROM v_booking ORDER BY state,city,branch",
        version=version,
    )
    categories = query(
        "SELECT DISTINCT category FROM v_booking ORDER BY category", version=version
    ).category.tolist()
    return (
        pd.Timestamp(bounds.lo).date(),
        pd.Timestamp(bounds.hi).date(),
        locations,
        categories,
    )
