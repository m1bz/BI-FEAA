"""Export curated, star-schema CSV tables from data/carrental.db for Excel PowerPivot (Homework 3)."""

from contextlib import closing
from pathlib import Path
import sqlite3

import pandas as pd

ROOT = Path(__file__).resolve().parent.parent
DB_PATH = ROOT / "data" / "carrental.db"
OUT_DIR = Path(__file__).resolve().parent / "data"


def build_calendar(start_date="2020-01-01", end_date="2025-12-31"):
    """Build a contiguous daily calendar dimension covering bookings, payments, and maintenance."""
    dates = pd.date_range(start=start_date, end=end_date, freq="D")
    return pd.DataFrame({
        "date": dates.strftime("%Y-%m-%d"),
        "year": dates.year,
        "quarter_num": dates.quarter,
        "quarter": "Q" + dates.quarter.astype(str),
        "month_num": dates.month,
        "month_name": dates.strftime("%B"),
        "year_month": dates.strftime("%Y-%m"),
        "day_of_week_num": dates.dayofweek + 1,  # 1 = Monday .. 7 = Sunday
        "day_name": dates.strftime("%A"),
        "is_weekend": (dates.dayofweek >= 5).astype(int),
    })


QUERIES = {
    "fact_bookings": """
        SELECT b.id AS booking_id,
               date(b.booking_date) AS booking_date,
               date(b.pickup_date) AS pickup_date,
               date(b.dropoff_date) AS dropoff_date,
               MAX(1, CAST(julianday(b.dropoff_date) - julianday(b.pickup_date) + 0.999999 AS INTEGER)) AS rental_days,
               b.customer_id,
               b.vehicle_id,
               b.pickup_location_id,
               b.dropoff_location_id,
               b.discount_id
        FROM bookings b
        ORDER BY b.id
    """,
    "fact_payments": """
        SELECT p.id AS payment_id,
               p.booking_id,
               date(p.payment_date) AS payment_date,
               p.payment_method_id,
               p.amount
        FROM payments p
        ORDER BY p.id
    """,
    "fact_maintenances": """
        SELECT m.id AS maintenance_id,
               m.vehicle_id,
               date(m.start_date) AS start_date,
               date(m.end_date) AS end_date,
               m.cost
        FROM maintenances m
        ORDER BY m.id
    """,
    "fact_insurances": """
        SELECT i.id AS insurance_id,
               i.booking_id,
               i.insurance_type_id,
               i.coverage_limit
        FROM insurances i
        ORDER BY i.id
    """,
    "dim_location": """
        SELECT id AS location_id,
               state,
               city,
               name AS branch_name
        FROM locations
        ORDER BY id
    """,
    "dim_vehicle": """
        SELECT v.id AS vehicle_id,
               c.name AS category,
               mf.name AS manufacturer,
               mo.name AS model,
               v.year AS model_year,
               r.daily_rate,
               r.weekly_rate,
               r.hourly_rate
        FROM vehicles v
        JOIN models mo ON mo.id = v.model_id
        JOIN manufacturers mf ON mf.id = mo.manufacturer_id
        JOIN categories c ON c.id = mo.category_id
        JOIN rates r ON r.category_id = c.id
        ORDER BY v.id
    """,
    "dim_customer": """
        SELECT c.id AS customer_id,
               date(c.birth_date) AS birth_date,
               m.tier AS membership_tier,
               m.discount_percent AS membership_discount_pct,
               d.income AS income_usd,
               ib.name AS income_band,
               e.name AS education,
               ms.name AS marital_status,
               d.is_synthetic
        FROM customers c
        JOIN memberships m ON m.id = c.membership_id
        LEFT JOIN customer_demographics d ON d.customer_id = c.id
        LEFT JOIN income_bands ib ON ib.id = d.income_band_id
        LEFT JOIN education_levels e ON e.id = d.education_id
        LEFT JOIN marital_statuses ms ON ms.id = d.marital_status_id
        ORDER BY c.id
    """,
    "dim_discount": """
        SELECT id AS discount_id,
               code AS discount_code,
               percent AS discount_percent
        FROM discounts
        ORDER BY id
    """,
    "dim_payment_method": """
        SELECT id AS payment_method_id,
               name AS payment_method
        FROM payment_methods
        ORDER BY id
    """,
    "dim_insurance_type": """
        SELECT id AS insurance_type_id,
               name AS insurance_name,
               daily_cost
        FROM insurance_types
        ORDER BY id
    """,
}


def main():
    if not DB_PATH.exists():
        raise FileNotFoundError(f"Database not found: {DB_PATH}")
    OUT_DIR.mkdir(parents=True, exist_ok=True)

    exported = {}
    with closing(sqlite3.connect(DB_PATH)) as con:
        for name, sql in QUERIES.items():
            df = pd.read_sql_query(sql, con)
            out_path = OUT_DIR / f"{name}.csv"
            df.to_csv(out_path, index=False, encoding="utf-8")
            exported[name] = (len(df), out_path.stat().st_size)

    calendar = build_calendar("2020-01-01", "2025-12-31")
    cal_path = OUT_DIR / "dim_calendar.csv"
    calendar.to_csv(cal_path, index=False, encoding="utf-8")
    exported["dim_calendar"] = (len(calendar), cal_path.stat().st_size)

    print(f"Exported {len(exported)} CSV files to {OUT_DIR}:")
    total_bytes = 0
    for name, (rows, size) in exported.items():
        total_bytes += size
        print(f"  {name}.csv: {rows:,} rows ({size / 1024:.1f} KB)")
    print(f"Total size: {total_bytes / (1024 * 1024):.2f} MB")


if __name__ == "__main__":
    main()
