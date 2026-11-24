"""Database models and query access for the SQLite-backed dashboard.

The source dataset is relational SQLite rather than an ORM-backed web service,
so this module defines the analytical SQL views and the shared query interface.
"""
from pathlib import Path
import sqlite3

import pandas as pd
import streamlit as st

DB_PATH = Path(__file__).resolve().parent / "data" / "carrental.db"

BOOKING_VIEW = """
CREATE VIEW IF NOT EXISTS v_booking AS
SELECT b.id booking_id, date(b.pickup_date) pickup_date,
       CAST(strftime('%Y', b.pickup_date) AS INTEGER) year,
       strftime('%Y-%m', b.pickup_date) month, c.name category,
       mo.name model, mf.name manufacturer, b.customer_id,
       CAST((julianday(date(b.pickup_date)) - julianday(cu.birth_date)) / 365.2425 AS INTEGER) age_at_pickup,
       CASE
         WHEN CAST((julianday(date(b.pickup_date))-julianday(cu.birth_date))/365.2425 AS INTEGER) BETWEEN 18 AND 29 THEN '18-29'
         WHEN CAST((julianday(date(b.pickup_date))-julianday(cu.birth_date))/365.2425 AS INTEGER) BETWEEN 30 AND 39 THEN '30-39'
         WHEN CAST((julianday(date(b.pickup_date))-julianday(cu.birth_date))/365.2425 AS INTEGER) BETWEEN 40 AND 49 THEN '40-49'
         WHEN CAST((julianday(date(b.pickup_date))-julianday(cu.birth_date))/365.2425 AS INTEGER) BETWEEN 50 AND 59 THEN '50-59'
         ELSE '60+' END age_band,
       mem.tier membership_tier,
       MAX(1, CAST(julianday(b.dropoff_date)-julianday(b.pickup_date)+0.999999 AS INTEGER)) days,
       p.amount recorded_revenue,
       r.daily_rate * MAX(1, CAST(julianday(b.dropoff_date)-julianday(b.pickup_date)+0.999999 AS INTEGER)) * (1-d.percent/100.0) est_revenue
FROM bookings b JOIN vehicles v ON v.id=b.vehicle_id
JOIN models mo ON mo.id=v.model_id JOIN manufacturers mf ON mf.id=mo.manufacturer_id
JOIN categories c ON c.id=mo.category_id
JOIN rates r ON r.category_id=c.id JOIN discounts d ON d.id=b.discount_id
JOIN customers cu ON cu.id=b.customer_id JOIN memberships mem ON mem.id=cu.membership_id
LEFT JOIN (SELECT booking_id, SUM(amount) amount FROM payments GROUP BY booking_id) p ON p.booking_id=b.id;
"""
COST_VIEW = """
CREATE VIEW IF NOT EXISTS v_costs AS
SELECT m.cost, c.name category, CAST(strftime('%Y',m.start_date) AS INTEGER) year,
       strftime('%Y-%m',m.start_date) month
FROM maintenances m JOIN vehicles v ON v.id=m.vehicle_id
JOIN models mo ON mo.id=v.model_id JOIN categories c ON c.id=mo.category_id
"""


def ensure_views():
    """Refresh the derived booking and cost views used by dashboard queries."""
    if not DB_PATH.exists():
        raise FileNotFoundError(f"Database missing: {DB_PATH}. Build it with: python build_db.py")
    with sqlite3.connect(DB_PATH) as con:
        con.executescript("DROP VIEW IF EXISTS v_booking; DROP VIEW IF EXISTS v_costs;")
        con.executescript(BOOKING_VIEW + COST_VIEW)


@st.cache_data(show_spinner=False)
def query(sql, params=()):
    ensure_views()
    with sqlite3.connect(DB_PATH) as con:
        return pd.read_sql_query(sql, con, params=params)


@st.cache_data(show_spinner=False)
def years():
    return query("SELECT DISTINCT year FROM v_booking ORDER BY year")["year"].tolist()


def where_clause(filters):
    """Build filters only from this explicit SQL column whitelist."""
    whitelist = {"year": "year", "category": "category", "model": "model", "age_band": "age_band", "membership_tier": "membership_tier"}
    clauses, params = [], []
    for key, value in filters.items():
        if value in (None, "All", "") or key not in whitelist:
            continue
        clauses.append(f"{whitelist[key]} = ?")
        params.append(value)
    return (" WHERE " + " AND ".join(clauses) if clauses else ""), params
