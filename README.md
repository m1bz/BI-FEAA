# Car Rental Decision Support

A Streamlit Business Intelligence dashboard for exploring the supplied 100k car-rental sample database. It uses Python, SQLite, pandas, NumPy, and Plotly, plus `streamlit-plotly-events2` for chart drill-down, `XlsxWriter` for Excel exports, and `ReportLab` for printable PDF summaries.

For a Romanian explanation of the data flow, dashboard pages, calculations, and generated demographics, see [EXPLICATII.md](EXPLICATII.md).

## Codebase guide

The codebase uses a flat, modular Streamlit layout with no redundant wrapper layers:

1. `app.py` configures the page, initializes SQLite analytical views via `models.ensure_views()`, renders the shared sidebar (`View` + dynamic `Revenue basis`), computes live payment coverage from the database, and dispatches the selected page from `views/`.
2. `models.py` defines `REVENUE_BASES`, the analytical SQL views (`v_booking` and `v_costs`), and cached, parameterized SQLite query helpers.
3. `forecasting.py` provides shared monthly-series preparation, forecast methods (`Seasonal`, `Linear trend`, `Average growth`), backtest MAE evaluation, and configurable confidence bounds (`CONFIDENCE_Z` + optional $\sqrt{h}$ horizon scaling).
4. `views/` contains the six Streamlit page renderers (`rental_mix.py`, `profitability.py`, `customer_profile.py`, `revenue_forecast.py`, `price_impact.py`, and `exports.py`).
5. `services/` holds pure data-processing and report-generation modules (`exports.py`, `maps.py`, `workbook.py`, `pdf.py`) with no Streamlit UI rendering.
6. `assets/` contains static presentation resources (`sidebar.css` and `map.html`).

In short: **`app.py` → `views/` → (`models.py`, `forecasting.py`, `services/`) → SQLite / `assets/`**.

### Files and folders

| Path | Purpose |
| --- | --- |
| `app.py` | Streamlit entry point, shared navigation, live payment coverage calculation, and flexible revenue-basis selector. |
| `models.py` | SQLite data layer. Defines `REVENUE_BASES`, `v_booking` (booking, customer, vehicle, and 5 revenue expressions), `v_costs`, cached queries, and `where_clause()`. |
| `forecasting.py` | Monthly series preparation, `Seasonal` / `Linear trend` / `Average growth` models, backtest MAE, and dynamic confidence intervals (`No band`, `80%`, `90%`, `95%`, `99%`, optional $\sqrt{h}$ scaling). |
| `views/__init__.py` | Marks `views` as a Python package. |
| `views/common.py` | Shared Streamlit helpers for tables, captions, sidebar lists, and chart-selection callbacks used for drill-down. |
| `views/rental_mix.py` | Booking counts and shares by category, year filter, and chart/sidebar drill-down into models. |
| `views/profitability.py` | Compares selected revenue basis, recorded maintenance cost, profit, and margin by category and year. |
| `views/customer_profile.py` | Groups bookings by age band, membership, or generated demographics; supports model-level drill-down. |
| `views/revenue_forecast.py` | Monthly history and forecast with optional category filter, selectable horizon (1–24 months), forecast method, and dynamic confidence band. |
| `views/price_impact.py` | Dynamic baseline year selector and category filter for simulating price and user-assumed demand changes. |
| `views/exports.py` | Filtered report preview, summary, forecast with dynamic bounds, interactive map, state scoring, and Excel/HTML/PDF downloads. |
| `services/__init__.py` | Marks `services` as a Python package. |
| `services/exports.py` | Parameterized SQL filtering, cached aggregations for any revenue basis in `REVENUE_BASES`, relative state scoring, and workbook table preparation. |
| `services/maps.py` | Builds US state choropleth maps (with optional proportional markers) and renders the standalone HTML map report from `assets/map.html`. |
| `services/workbook.py` | Writes the multi-sheet Excel workbook with `XlsxWriter`, dynamic bound labels, native charts, and conditional formatting. |
| `services/pdf.py` | Builds the printable A4 PDF summary with `ReportLab`. |
| `assets/sidebar.css` | Custom sidebar styling loaded by `app.py`. |
| `assets/map.html` | HTML template filled by `services/maps.py`. |
| `build_db.py` | Converts the included PostgreSQL dump into SQLite, creates indexes, and verifies row counts and date range. |
| `generate_demographics.py` | Generates reproducible synthetic income, education, and marital-status tables, creates `v_customer_profile`, and validates records. |
| `tests/test_exports.py` | Reconciles export aggregates with source tables, tests all revenue bases, forecast boundaries, Excel XML/charts, and map HTML output. |
| `tests/test_core.py` | Unit tests for dynamic forecast bounds, $\sqrt{h}$ horizon scaling, dynamic DB helpers, profitability, and price-scenario logic. |
| `data/car-rental-sample-database-100k-v2-postgres.sql` | Source SQL dump used by `build_db.py` to recreate the original dataset in SQLite. |
| `data/carrental.db` | Ready-to-use SQLite database, included so the app can start without rebuilding data. |
| `requirements.txt` | Pins Python packages needed by the dashboard, exports, and data generator. |
| `README.md` | Setup, architecture, run instructions, and project notes. |
| `EXPLICATII.md` | Romanian-language explanation of the data, dashboard pages, calculations, and synthetic demographics. |
| `PRESENTATION.md` | Short, ready-to-present project walkthrough and explanation of analytical limits. |

### Data flow and derived data

The app reads `data/carrental.db`. `models.ensure_views()` creates or refreshes `v_booking` and `v_costs` when needed; these are SQL views over the source tables, not copied data.

`generate_demographics.py` adds synthetic demographic tables and `v_customer_profile`. Age band and membership work with the original database; income, education, and marital status appear once the generator has been run (already included in the checked-in database).

Exports opens with the full dataset. Main filters are pickup dates, pickup states, and car categories; branches and text search live under **Advanced location filters**. **Apply data filters** updates all export tabs and clears stale download snapshots.

- **Summary** shows bookings, revenue, revenue per booking, payment coverage, and leading categories.
- **Forecast** excludes partial boundary months and fills missing interior months with zero; users can choose the method, horizon, confidence band (`80%`, `90%`, `95%`, `99%`, or `No band`), and whether bounds scale with $\sqrt{h}$.
- **Map and states** offers an interactive US state map with optional markers and relative scoring (`Low`/`Medium`/`High`) when at least two states are selected.
- **Downloads** prepares the multi-sheet Excel workbook (`Summary`, `Monthly`, `By Category`, `By State`, `Payment Methods`, `Forecast`, `Settings`, `Charts`, and optional `Booking Detail`) and printable PDF summary. HTML map downloads are prepared in **Map and states**.

## Run locally

Run these commands from this project directory on **Linux / macOS**:

```bash
python3 -m venv .venv
source .venv/bin/activate
python -m pip install -r requirements.txt
streamlit run app.py
```

On **Windows (PowerShell)**:

```powershell
python -m venv .venv
.\.venv\Scripts\Activate.ps1
python -m pip install -r requirements.txt
streamlit run app.py
```

To run without activating the virtual environment on macOS/Linux: `./.venv/bin/streamlit run app.py`. You can pass any Streamlit flag, for example `streamlit run app.py --server.port 8502`.

Run all unit tests:

```bash
python -m unittest discover -s tests -v
```

If you need to rebuild `data/carrental.db` from the SQL source, run:

```bash
python build_db.py
python generate_demographics.py
```

**Rebuilding the database replaces `data/carrental.db`.** Run `generate_demographics.py` afterward to recreate the synthetic customer profile tables.

## Dashboard pages

1. **Rental mix** — booking counts and category shares; filter by year and drill into models via chart or sidebar.
2. **Profitability** — categories ranked by selected revenue less recorded fleet maintenance, with margin and result per booking.
3. **Customer profile** — category shares within each age-at-pickup, membership, or synthetic demographic group.
4. **Revenue forecast** — historical monthly revenue plus configurable horizon, optional category filter, forecast method, and dynamic confidence bounds.
5. **Price impact** — scenario comparison for price and user-selected demand changes against any chosen baseline year (or all years).
6. **Exports** — filtered summary, forecast with historical MAE and dynamic confidence bounds, interactive geography, and Excel, HTML, and PDF downloads.

### Flexible revenue bases

The **Revenue basis** selector in the sidebar applies across all revenue-aware views and exports:

- **Recorded payments (`recorded_revenue`)** — sums amounts in `payments` (covers only bookings with a payment record; the live coverage percentage is computed from the database).
- **Estimated (daily net) (`est_revenue`)** — `rates.daily_rate × rental days × (1 − discount)` across all bookings.
- **Estimated (daily gross) (`est_gross_revenue`)** — `rates.daily_rate × rental days` before discounts across all bookings.
- **Estimated (weekly + daily net) (`est_weekly_revenue`)** — `((days ÷ 7) × rates.weekly_rate + (days mod 7) × rates.daily_rate) × (1 − discount)` across all bookings.
- **Estimated (daily net + insurance) (`est_total_with_insurance`)** — daily net estimate plus `insurance_types.daily_cost × rental days` for bookings with recorded insurance.

All estimated bases are rate-based calculations rather than proof of collected cash, and the dataset does not specify a currency.

## Generated customer demographics

The original sample does not contain customer income, education, or marital status. `generate_demographics.py` adds those fields to separate tables without altering original source tables, and marks them as **GENERATED** in Customer Profile.

Generation is reproducible with NumPy seed 42 and sorted customer IDs:

- Income is nominal USD, clipped to $20,000–$250,000: `(24,000 + 950 × age at 2025-12-31) × membership multiplier × mean-adjusted lognormal noise (sigma 0.35)`.
- Education is sampled by income percentile (<33rd, 33rd–75th, >75th) and age (≤35, >35).
- Marital status is sampled by age band.
