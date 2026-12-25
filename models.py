"""Database models, revenue definitions, and query access for SQLite."""

from contextlib import closing
from pathlib import Path
import sqlite3

import pandas as pd
import streamlit as st

DB_PATH = Path(__file__).resolve().parent / "data" / "carrental.db"

REVENUE_BASES = {
    "recorded_revenue": {
        "label": "Recorded payments",
        "short_label": "Recorded",
        "description": "Observed amounts from recorded payment transactions.",
    },
    "est_revenue": {
        "label": "Estimated (daily net)",
        "short_label": "Estimated (daily net)",
        "description": "All bookings: daily rate × rental days × (1 − discount).",
    },
    "est_gross_revenue": {
        "label": "Estimated (daily gross)",
        "short_label": "Estimated (daily gross)",
        "description": "All bookings: daily rate × rental days before discounts.",
    },
    "est_weekly_revenue": {
        "label": "Estimated (weekly + daily net)",
        "short_label": "Estimated (weekly+daily)",
        "description": "All bookings: full weeks at weekly rate + remaining days at daily rate, net of discount.",
    },
    "est_total_with_insurance": {
        "label": "Estimated (daily net + insurance)",
        "short_label": "Estimated (+ insurance)",
        "description": "All bookings: daily net estimate plus recorded insurance daily costs.",
    },
}

BOOKING_VIEW = """
CREATE VIEW v_booking AS
WITH booking_age AS (
    SELECT b.*, cu.membership_id,
           CAST(strftime('%Y', b.pickup_date) AS INTEGER)
           - CAST(strftime('%Y', cu.birth_date) AS INTEGER)
           - (strftime('%m-%d', b.pickup_date) < strftime('%m-%d', cu.birth_date)) age
    FROM bookings b JOIN customers cu ON cu.id=b.customer_id
),
booking_days AS (
    SELECT b.*,
           MAX(1, CAST(julianday(b.dropoff_date)-julianday(b.pickup_date)+0.999999 AS INTEGER)) days
    FROM booking_age b
)
SELECT b.id booking_id, date(b.pickup_date) pickup_date,
       CAST(strftime('%Y', b.pickup_date) AS INTEGER) year,
       strftime('%Y-%m', b.pickup_date) month, c.name category,
       mo.name model, mf.name manufacturer, b.customer_id,
       b.pickup_location_id, b.dropoff_location_id,
       lp.city pickup_city, lp.state pickup_state, lp.name pickup_branch,
       ld.city dropoff_city, ld.state dropoff_state, ld.name dropoff_branch,
       b.age age_at_pickup,
       CASE
         WHEN b.age IS NULL OR b.age < 0 THEN 'Unknown'
         WHEN b.age < 18 THEN 'Under 18'
         WHEN b.age < 30 THEN '18-29'
         WHEN b.age < 40 THEN '30-39'
         WHEN b.age < 50 THEN '40-49'
         WHEN b.age < 60 THEN '50-59'
         ELSE '60+' END age_band,
       mem.tier membership_tier,
       b.days,
       p.amount recorded_revenue,
       r.daily_rate * b.days * (1 - d.percent / 100.0) est_revenue,
       r.daily_rate * b.days est_gross_revenue,
       ((b.days / 7) * r.weekly_rate + (b.days % 7) * r.daily_rate) * (1 - d.percent / 100.0) est_weekly_revenue,
       r.daily_rate * b.days * (1 - d.percent / 100.0) + COALESCE(it.daily_cost, 0) * b.days est_total_with_insurance
FROM booking_days b JOIN vehicles v ON v.id=b.vehicle_id
JOIN models mo ON mo.id=v.model_id JOIN manufacturers mf ON mf.id=mo.manufacturer_id
JOIN categories c ON c.id=mo.category_id
JOIN rates r ON r.category_id=c.id JOIN discounts d ON d.id=b.discount_id
JOIN memberships mem ON mem.id=b.membership_id
JOIN locations lp ON lp.id=b.pickup_location_id
JOIN locations ld ON ld.id=b.dropoff_location_id
LEFT JOIN (SELECT booking_id, SUM(amount) amount FROM payments GROUP BY booking_id) p ON p.booking_id=b.id
LEFT JOIN insurances ins ON ins.booking_id=b.id
LEFT JOIN insurance_types it ON it.id=ins.insurance_type_id;
"""
COST_VIEW = """
CREATE VIEW v_costs AS
SELECT m.cost, c.name category, CAST(strftime('%Y',m.start_date) AS INTEGER) year,
       strftime('%Y-%m',m.start_date) month
FROM maintenances m JOIN vehicles v ON v.id=m.vehicle_id
JOIN models mo ON mo.id=v.model_id JOIN categories c ON c.id=mo.category_id
"""
ANALYTICAL_VIEWS = {"v_booking": BOOKING_VIEW, "v_costs": COST_VIEW}


def ensure_views():
    """Create or refresh analytical views only when they are missing or outdated."""
    if not DB_PATH.exists():
        raise FileNotFoundError(
            f"Database missing: {DB_PATH}. Build it with: python build_db.py"
        )
    with closing(sqlite3.connect(DB_PATH)) as con:
        definitions = dict(con.execute(
            "SELECT name, sql FROM sqlite_master WHERE type='view' "
            "AND name IN ('v_booking', 'v_costs')"
        ))
        stale = {
            name: sql.strip().rstrip(";")
            for name, sql in ANALYTICAL_VIEWS.items()
            if definitions.get(name) != sql.strip().rstrip(";")
        }
        if stale:
            with con:
                for name, sql in stale.items():
                    con.execute(f"DROP VIEW IF EXISTS {name}")
                    con.execute(sql)


@st.cache_data(show_spinner=False)
def query(sql, params=(), version=None):
    ensure_views()
    with closing(sqlite3.connect(DB_PATH)) as con:
        return pd.read_sql_query(sql, con, params=params)


@st.cache_data(show_spinner=False)
def years():
    return query("SELECT DISTINCT year FROM v_booking ORDER BY year")["year"].tolist()


@st.cache_data(show_spinner=False)
def categories():
    return query("SELECT DISTINCT category FROM v_booking ORDER BY category")["category"].tolist()


@st.cache_data(show_spinner=False)
def booking_payment_coverage():
    """Return (paid_bookings, total_bookings, coverage_pct) dynamically from SQLite."""
    row = query(
        "SELECT COUNT(recorded_revenue) paid, COUNT(*) total FROM v_booking"
    ).iloc[0]
    paid, total = int(row.paid), int(row.total)
    pct = (100.0 * paid / total) if total else 0.0
    return paid, total, pct


def where_clause(filters):
    """Build filters only from this explicit SQL column whitelist."""
    whitelist = {
        "year": "year",
        "category": "category",
        "model": "model",
        "age_band": "age_band",
        "membership_tier": "membership_tier",
    }
    clauses, params = [], []
    for key, value in filters.items():
        if value in (None, "All", "") or key not in whitelist:
            continue
        clauses.append(f"{whitelist[key]} = ?")
        params.append(value)
    return (" WHERE " + " AND ".join(clauses) if clauses else ""), params
