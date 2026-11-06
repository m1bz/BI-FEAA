# Car Rental Decision Support

A small Streamlit app for exploring the supplied 100k car-rental sample database. It uses Python, SQLite, pandas, NumPy, and Plotly.

For a Romanian explanation of the data flow, dashboard pages, calculations, and generated demographics, see [EXPLICATII.md](EXPLICATII.md).

## Project files

- `app.py` — the five dashboard pages and their controls.
- `db.py` — shared SQLite access and booking/cost views.
- `build_db.py` — builds `data/carrental.db` from the included PostgreSQL SQL dump.
- `generate_demographics.py` — creates reproducible, synthetic customer demographics after the app database exists.
- `views/` — view package directory.
- `requirements.txt` — pinned Python dependencies.
- `data/car-rental-sample-database-100k-v2-postgres.sql` — source data needed to rebuild the database.
- `data/carrental.db` — ready-to-use SQLite database. It is included so the app can start immediately after cloning.

## Run locally

Run these commands from this project directory. On Linux:

```bash
python3 -m venv .venv
source .venv/bin/activate
python -m pip install -r requirements.txt
./.venv/bin/streamlit run app.py
```

The checked-in `data/carrental.db` is ready to use. If you need to rebuild it from the SQL source, run:

```bash
python build_db.py
python generate_demographics.py
```

**Rebuilding the database replaces `data/carrental.db`.** Run the demographics generator again afterward; it recreates the generated customer data. Both scripts resolve their paths relative to their own location and can be called by absolute script path from another working directory.

If `python` is not available on your system, activate `.venv` first or use `python3` for the scripts. To start the app without activating the environment, use `./.venv/bin/streamlit run app.py`.

## Dashboard pages

1. **Rental mix** — booking counts and category shares; filter by year and drill into models.
2. **Profitability** — revenue, maintenance costs, profit, and margin by category and year.
3. **Customer profile** — rental category by age, membership, generated income band, education, or marital status.
4. **Revenue forecast** — historical monthly revenue plus a selectable forecast horizon and method.
5. **Price impact** — scenario comparison for price changes and a user-selected demand-elasticity assumption.

The Revenue basis selector applies across views:

- **Recorded payments** sums amounts in `payments`. In this sample, only about 35% of bookings have a payment record, so it represents observed payments for that subset.
- **Estimated** calculates every booking from `rates.daily_rate × rental days × (1 − booking discount)`. It covers bookings without a payment too, but it is a rate-based estimate, not evidence of money received.

Profit subtracts recorded maintenance costs. Those costs cover the fleet while Recorded payments covers only paid bookings, so profit on that basis is understated. The price-impact elasticity is an assumption, not a value learned from the data.

## Generated customer demographics

The original sample does not contain customer income, education, or marital status. The generator adds those fields to separate tables and does not alter original customers, bookings, vehicles, payments, or other source tables.

**These demographic values were generated for this project and are not present in the original car-rental dataset.** The Customer Profile selectors mark those fields as **GENERATED**.

Generation is reproducible with NumPy seed 42 and sorted customer IDs:

- Income is nominal USD, clipped to $20,000–$250,000. The age curve is `24,000 + 950 × age at 2025-12-31`, multiplied by membership factors: standard 1.00, silver 1.05, gold 1.10, platinum 1.15. Mean-adjusted lognormal noise uses sigma 0.35. Rental categories and daily rates do not determine income.
- Education is sampled by income percentile (<33rd, 33rd–75th, >75th) and age (≤35, >35). In High school/Bachelor/Master/Doctorate order: low income young [0.50, 0.39, 0.10, 0.01], low older [0.48, 0.35, 0.15, 0.02], middle young [0.30, 0.52, 0.16, 0.02], middle older [0.34, 0.45, 0.19, 0.02], high young [0.15, 0.50, 0.30, 0.05], high older [0.20, 0.43, 0.31, 0.06].
- Marital status is sampled by age band. In Single/Married/Divorced/Widowed order: 18–29 [0.72, 0.20, 0.07, 0.01], 30–39 [0.35, 0.52, 0.10, 0.03], 40–49 [0.22, 0.62, 0.12, 0.04], 50–59 [0.20, 0.58, 0.16, 0.06], 60+ [0.18, 0.52, 0.20, 0.10].

The generator can be rerun safely; it replaces only rows in `customer_demographics` and validates row counts, nulls, income bands, foreign keys, and the profile view.

## Upload the project to GitHub

From this directory, initialize Git and commit the project files:

```bash
git init
git add .gitignore README.md app.py db.py build_db.py generate_demographics.py requirements.txt views data
git commit -m "Add car rental decision support app"
git branch -M main
git remote add origin https://github.com/YOUR-USERNAME/YOUR-REPOSITORY.git
git push -u origin main
```

Create an empty repository on GitHub first, then replace the example remote URL with its URL. Do not upload `.venv/`, Python cache files, or personal credentials. `.gitignore` excludes the environment, caches, and local Streamlit secrets. Keep both the SQL source and `carrental.db` in the repository: the database makes the app ready immediately, while the SQL source lets someone rebuild it.
