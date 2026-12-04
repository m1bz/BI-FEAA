"""Add reproducible, explicitly synthetic customer demographics."""
from pathlib import Path
import sqlite3

import numpy as np
from models import DB_PATH, ensure_views


ROOT = Path(__file__).resolve().parent
DISCLOSURE = "These demographic values were generated for this project and are not present in the original car-rental dataset."
SEED = 42

EDUCATION = ["High school", "Bachelor", "Master", "Doctorate"]
MARITAL = ["Single", "Married", "Divorced", "Widowed"]
INCOME_BANDS = [
    ("<30k", 0, 30000),
    ("30-60k", 30000, 60000),
    ("60-100k", 60000, 100000),
    ("100k+", 100000, None),
]
TIER_MULTIPLIER = {"standard": 1.00, "silver": 1.05, "gold": 1.10, "platinum": 1.15}

# Education probabilities, in EDUCATION order, for income-percentile bands
# (<33rd, 33rd-75th, >75th) crossed with age (<=35, >35).
EDUCATION_PROBABILITIES = {
    ("low", "young"): [0.50, 0.39, 0.10, 0.01],
    ("low", "older"): [0.48, 0.35, 0.15, 0.02],
    ("middle", "young"): [0.30, 0.52, 0.16, 0.02],
    ("middle", "older"): [0.34, 0.45, 0.19, 0.02],
    ("high", "young"): [0.15, 0.50, 0.30, 0.05],
    ("high", "older"): [0.20, 0.43, 0.31, 0.06],
}
MARITAL_PROBABILITIES = {
    "18-29": [0.72, 0.20, 0.07, 0.01],
    "30-39": [0.35, 0.52, 0.10, 0.03],
    "40-49": [0.22, 0.62, 0.12, 0.04],
    "50-59": [0.20, 0.58, 0.16, 0.06],
    "60+": [0.18, 0.52, 0.20, 0.10],
}


def age_band(age):
    if age < 30:
        return "18-29"
    if age < 40:
        return "30-39"
    if age < 50:
        return "40-49"
    if age < 60:
        return "50-59"
    return "60+"


def create_tables(con):
    con.executescript("""
        CREATE TABLE IF NOT EXISTS education_levels (
            id INTEGER PRIMARY KEY,
            name TEXT NOT NULL UNIQUE
        );
        CREATE TABLE IF NOT EXISTS marital_statuses (
            id INTEGER PRIMARY KEY,
            name TEXT NOT NULL UNIQUE
        );
        CREATE TABLE IF NOT EXISTS income_bands (
            id INTEGER PRIMARY KEY,
            name TEXT NOT NULL UNIQUE,
            minimum_income INTEGER NOT NULL,
            maximum_income INTEGER
        );
        CREATE TABLE IF NOT EXISTS customer_demographics (
            customer_id INTEGER PRIMARY KEY REFERENCES customers(id),
            income INTEGER NOT NULL,
            income_band_id INTEGER NOT NULL REFERENCES income_bands(id),
            education_id INTEGER NOT NULL REFERENCES education_levels(id),
            marital_status_id INTEGER NOT NULL REFERENCES marital_statuses(id),
            is_synthetic INTEGER NOT NULL DEFAULT 1 CHECK (is_synthetic = 1)
        );
    """)
    con.executemany("INSERT INTO education_levels(name) VALUES (?) ON CONFLICT(name) DO NOTHING", [(x,) for x in EDUCATION])
    con.executemany("INSERT INTO marital_statuses(name) VALUES (?) ON CONFLICT(name) DO NOTHING", [(x,) for x in MARITAL])
    con.executemany(
        "INSERT INTO income_bands(name,minimum_income,maximum_income) VALUES (?,?,?) ON CONFLICT(name) DO NOTHING",
        INCOME_BANDS,
    )


def main():
    if not (ROOT / "app.py").is_file():
        raise SystemExit(f"App not found: {ROOT / 'app.py'}; generate demographics only after app and database exist.")
    if not DB_PATH.is_file():
        raise SystemExit(f"Database not found: {DB_PATH}; build the car rental database first.")

    rng = np.random.default_rng(SEED)
    con = sqlite3.connect(DB_PATH)
    con.execute("PRAGMA foreign_keys = ON")
    try:
        create_tables(con)
        con.commit()
        with con:
            customers = con.execute("""
                SELECT c.id, c.birth_date, m.tier
                FROM customers c JOIN memberships m ON m.id=c.membership_id
                ORDER BY c.id
            """).fetchall()
            customer_count = con.execute("SELECT COUNT(*) FROM customers").fetchone()[0]
            if customer_count != 4000:
                raise RuntimeError(f"Expected 4000 customers, found {customer_count}; refusing generation.")

            # Income depends on age and membership only, never rental categories or rates.
            ages = np.array([
                int((np.datetime64("2025-12-31") - np.datetime64(row[1])) / np.timedelta64(1, "D") / 365.2425)
                for row in customers
            ])
            tiers = [row[2] for row in customers]
            sigma = 0.35
            noise = rng.lognormal(mean=-(sigma ** 2) / 2, sigma=sigma, size=len(customers))
            raw_income = np.array([24000 + 950 * age for age in ages]) * np.array([TIER_MULTIPLIER[t] for t in tiers]) * noise
            income = np.rint(np.clip(raw_income, 20000, 250000)).astype(int)
            percentiles = pd_rank(income)
            education = []
            marital = []
            for age, pct in zip(ages, percentiles):
                band = "low" if pct < 0.33 else "middle" if pct < 0.75 else "high"
                age_group = "young" if age <= 35 else "older"
                education.append(rng.choice(EDUCATION, p=EDUCATION_PROBABILITIES[(band, age_group)]))
                marital.append(rng.choice(MARITAL, p=MARITAL_PROBABILITIES[age_band(age)]))

            income_id = {name: ident for ident, name in con.execute("SELECT id,name FROM income_bands")}
            education_id = {name: ident for ident, name in con.execute("SELECT id,name FROM education_levels")}
            marital_id = {name: ident for ident, name in con.execute("SELECT id,name FROM marital_statuses")}
            rows = []
            for customer, amount, degree, status in zip(customers, income, education, marital):
                band_name = next(name for name, low, high in INCOME_BANDS if amount >= low and (high is None or amount < high))
                rows.append((customer[0], int(amount), income_id[band_name], education_id[degree], marital_id[status], 1))

            con.execute("DELETE FROM customer_demographics")
            con.executemany("""
                INSERT INTO customer_demographics
                    (customer_id,income,income_band_id,education_id,marital_status_id,is_synthetic)
                VALUES (?,?,?,?,?,?)
            """, rows)
            con.execute("""
                CREATE VIEW IF NOT EXISTS v_customer_profile AS
                SELECT c.id customer_id,
                       CAST((julianday('2025-12-31')-julianday(c.birth_date))/365.2425 AS INTEGER) age,
                       CASE
                         WHEN CAST((julianday('2025-12-31')-julianday(c.birth_date))/365.2425 AS INTEGER) BETWEEN 18 AND 29 THEN '18-29'
                         WHEN CAST((julianday('2025-12-31')-julianday(c.birth_date))/365.2425 AS INTEGER) BETWEEN 30 AND 39 THEN '30-39'
                         WHEN CAST((julianday('2025-12-31')-julianday(c.birth_date))/365.2425 AS INTEGER) BETWEEN 40 AND 49 THEN '40-49'
                         WHEN CAST((julianday('2025-12-31')-julianday(c.birth_date))/365.2425 AS INTEGER) BETWEEN 50 AND 59 THEN '50-59'
                         ELSE '60+' END age_band,
                       m.tier membership_tier, d.income, ib.name income_band,
                       e.name education, ms.name marital_status, d.is_synthetic
                FROM customers c JOIN memberships m ON m.id=c.membership_id
                JOIN customer_demographics d ON d.customer_id=c.id
                JOIN income_bands ib ON ib.id=d.income_band_id
                JOIN education_levels e ON e.id=d.education_id
                JOIN marital_statuses ms ON ms.id=d.marital_status_id;
            """)
    finally:
        con.close()

    print(DISCLOSURE)
    print(f"Generated {len(rows)} rows with seed {SEED}; all original source tables were left unchanged.")
    print("Income: nominal USD, $20,000-$250,000; (24,000 + 950 × age) × tier multiplier × mean-adjusted lognormal noise (sigma 0.35).")
    print("Education and marital status sampled from the documented probability tables in generate_demographics.py and README.md.")


def pd_rank(values):
    """Return average ranks for ties, scaled to the 0-1 percentile range."""
    values = np.asarray(values)
    _, inverse, counts = np.unique(values, return_inverse=True, return_counts=True)
    starts = np.cumsum(np.r_[0, counts[:-1]])
    average_ranks = starts + (counts + 1) / 2
    return average_ranks[inverse] / len(values)


def cramers_v(con, left, right):
    rows = con.execute(
        f"SELECT {left}, {right}, COUNT(*) FROM v_customer_profile p "
        f"JOIN v_booking b USING(customer_id) GROUP BY {left},{right}"
    ).fetchall()
    left_values = sorted({r[0] for r in rows})
    right_values = sorted({r[1] for r in rows})
    table = np.zeros((len(left_values), len(right_values)))
    li = {value: i for i, value in enumerate(left_values)}
    ri = {value: i for i, value in enumerate(right_values)}
    for a, b, count in rows:
        table[li[a], ri[b]] = count
    total = table.sum()
    expected = table.sum(axis=1, keepdims=True) @ table.sum(axis=0, keepdims=True) / total
    chi2 = np.sum((table-expected)**2/expected)
    value = float(np.sqrt(chi2/(total*min(table.shape[0]-1,table.shape[1]-1))))
    return value, table, left_values, right_values


def validate():
    ensure_views()
    con = sqlite3.connect(f"file:{DB_PATH}?mode=ro", uri=True)
    try:
        count = con.execute("SELECT COUNT(*) FROM customer_demographics").fetchone()[0]
        nulls = con.execute("SELECT COUNT(*) FROM customer_demographics WHERE income IS NULL OR income_band_id IS NULL OR education_id IS NULL OR marital_status_id IS NULL OR is_synthetic IS NULL").fetchone()[0]
        non_synthetic = con.execute("SELECT COUNT(*) FROM customer_demographics WHERE is_synthetic != 1").fetchone()[0]
        invalid_categories = con.execute("""
            SELECT COUNT(*) FROM customer_demographics d
            LEFT JOIN income_bands ib ON ib.id=d.income_band_id
            LEFT JOIN education_levels e ON e.id=d.education_id
            LEFT JOIN marital_statuses ms ON ms.id=d.marital_status_id
            WHERE ib.name IS NULL OR e.name IS NULL OR ms.name IS NULL
               OR NOT ((ib.name='<30k' AND d.income<30000)
                    OR (ib.name='30-60k' AND d.income>=30000 AND d.income<60000)
                    OR (ib.name='60-100k' AND d.income>=60000 AND d.income<100000)
                    OR (ib.name='100k+' AND d.income>=100000))
        """).fetchone()[0]
        fk_errors = con.execute("PRAGMA foreign_key_check").fetchall()
        profile_count = con.execute("SELECT COUNT(*) FROM v_customer_profile").fetchone()[0]
        print(f"Validation: rows={count}, profile rows={profile_count}, NULL fields={nulls}, non-synthetic={non_synthetic}, invalid category/range={invalid_categories}, FK violations={len(fk_errors)}")
        print("Categories:", {"income bands": [x[0] for x in con.execute("SELECT name FROM income_bands ORDER BY minimum_income")], "education": [x[0] for x in con.execute("SELECT name FROM education_levels ORDER BY id")], "marital status": [x[0] for x in con.execute("SELECT name FROM marital_statuses ORDER BY id")]})
        for field in ["p.income_band", "p.education", "p.marital_status"]:
            v, table, groups, cats = cramers_v(con, field, "b.category")
            print(f"Cramer's V {field} vs rental category: {v:.4f}")
            for i, group in enumerate(groups):
                n = table[i].sum()
                print("  " + group + ": " + ", ".join(f"{cat}={int(table[i,j])} ({table[i,j]/n:.1%})" for j,cat in enumerate(cats)))
        values = con.execute("SELECT income, age, education FROM v_customer_profile ORDER BY customer_id").fetchall()
        income_ranks = pd_rank([r[0] for r in values])
        rho_age = np.corrcoef(income_ranks, pd_rank([r[1] for r in values]))[0,1]
        education_order = {name: i for i, name in enumerate(EDUCATION)}
        rho_education = np.corrcoef(income_ranks, pd_rank([education_order[r[2]] for r in values]))[0,1]
        print(f"Spearman rho income vs age: {rho_age:.4f}; income vs education (ordered): {rho_education:.4f}")
        if count != 4000 or profile_count != 4000 or nulls or non_synthetic or invalid_categories or fk_errors:
            raise RuntimeError("Demographic validation failed.")
    finally:
        con.close()


if __name__ == "__main__":
    main()
    validate()
