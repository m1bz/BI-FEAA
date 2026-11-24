# Car Rental Decision Support

A small Streamlit app for exploring the supplied 100k car-rental sample database. It uses Python, SQLite, pandas, NumPy, and Plotly, plus a Plotly click-event component for chart drill-down.

For a Romanian explanation of the data flow, dashboard pages, calculations, and generated demographics, see [EXPLICATII.md](EXPLICATII.md).

## Codebase guide

This is a **Streamlit application**, not a Django or REST project. It has no HTTP endpoints, so `urls.py` is a page registry for the sidebar and `serializers.py` shapes pandas tables for display. The familiar names separate responsibilities without adding an unused web framework.

### How the app runs

1. `manage.py` starts Streamlit with the same Python interpreter used to run the launcher. It points Streamlit at this project's `app.py` and forwards extra command-line options.
2. `app.py` sets the page layout, checks that the SQLite database is available, prepares the shared sidebar, and reads the selected page and revenue basis.
3. `urls.py` maps the selected sidebar label to the matching function in `views/`.
4. The page renderer requests data through `models.py`. That module creates the shared SQL analysis views and runs parameterized, cached SQL queries against SQLite.
5. The page may pass query results through `serializers.py` to calculate the columns shown in its table. It then renders tables, charts, controls, and insights with Streamlit. The Exports frontend uses services to prepare downloadable Excel and HTML reports.

In short: **`manage.py` → `app.py` → `urls.py` → `views/` → `models.py` → SQLite**, with `serializers.py` shaping selected query results for display.

### Files and folders

| Path | Purpose |
| --- | --- |
| `manage.py` | Starts the Streamlit server. Run `python manage.py`; it also accepts `python manage.py runserver` and passes additional options to Streamlit. |
| `app.py` | App entry point. Sets the page layout, handles missing-database errors, renders shared navigation and revenue-basis controls, then dispatches the selected page. |
| `urls.py` | Associates each sidebar page name with its renderer. This is Streamlit navigation configuration, not a set of browser URL routes. |
| `models.py` | SQLite data layer. Defines the database path and SQL for `v_booking` (booking, customer, vehicle, and revenue fields) and `v_costs` (maintenance costs by category and date); also provides cached query helpers and a filter-column whitelist. |
| `db.py` | Compatibility layer that re-exports the data access names from `models.py` for older scripts or notebooks using `import db`. New app code imports from `models.py`. |
| `serializers.py` | Turns raw pandas query results into profitability, forecast, and price-scenario tables. It contains calculations for profit/margin, forecast intervals, and scenario deltas. |
| `forecasting.py` | Shared monthly-series preparation and forecast methods used by both the Revenue forecast page and the export workbook. |
| `exporters.py` | Compatibility imports for the Excel writer in `services/workbook.py` and geographic rendering in `frontend/maps.py`. |
| `views/__init__.py` | Marks `views` as a Python package. |
| `views/common.py` | Shared Streamlit helpers for tables, captions, sidebar lists, and chart-selection callbacks used for drill-down. |
| `views/rental_mix.py` | Shows booking counts and shares by category, supports year filtering, and drills from categories into models via chart or sidebar selection. |
| `views/profitability.py` | Compares revenue, maintenance cost, profit, and margin by category and selected year. |
| `views/customer_profile.py` | Groups bookings by age, membership, or generated demographics; lets users inspect a group’s categories and models. |
| `views/revenue_forecast.py` | Builds the monthly history and forecast using the selected horizon and Seasonal, Linear trend, or Average growth method. |
| `views/price_impact.py` | Applies the chosen price change and elasticity assumption to the 2025 revenue baseline. |
| `views/exports.py` | Connects the page registry to `frontend/exports.py`. |
| `build_db.py` | Converts the included PostgreSQL dump into SQLite, creates useful indexes, and checks expected row counts and date range. Rebuilding replaces the existing database. |
| `generate_demographics.py` | Generates reproducible synthetic income, education, and marital-status data, creates the customer profile view, and validates the generated records. |
| `PRESENTATION.md` | Short, ready-to-present project walkthrough and explanation of its analytical limits. |
| `requirements.txt` | Pins the Python packages needed by the dashboard and data generator. |
| `.gitignore` | Excludes the virtual environment, Python cache files, and local Streamlit secrets from Git. |
| `data/car-rental-sample-database-100k-v2-postgres.sql` | Source SQL dump used by `build_db.py` to recreate the original dataset in SQLite. |
| `data/carrental.db` | Ready-to-use SQLite database, included so the app can start without rebuilding data. |
| `README.md` | Setup, architecture, run instructions, and project notes. |
| `EXPLICATII.md` | Romanian-language explanation of the data, dashboard pages, calculations, and synthetic demographics. |

### Data flow and derived data

The app reads the supplied SQLite database. `models.ensure_views()` creates the analytical `v_booking` and `v_costs` views when the app starts; these are SQL views over the source tables, not copied data. `v_booking` includes pickup and drop-off branch, city, and state. Queries from the page modules go through `models.query()` and are cached by Streamlit.

`generate_demographics.py` adds synthetic demographic tables and a `v_customer_profile` view. The generator is separate from normal app startup. Age band and membership analysis work with the supplied database; generated income, education, and marital-status dimensions appear after the generator has been run. These values are synthetic, not facts from the original rental dataset.

The Exports page has independent sections. Apply the date/location/category filters once; their cached dataset is reused when changing weights, forecast settings, or the map metric. Streamlit fragments rerun only the section being edited. The workbook and HTML are built separately when their **Prepare** buttons are clicked. Downloads rerun only their own fragment, using the saved bytes, and never trigger another database scan or rebuild.

The default workbook contains Summary, Monthly, By Category, By State, Payment Methods, Forecast, Settings, and Charts. Enable **Include individual booking detail** for an additional sheet. Data sheets use the normal Excel grid: column headings in row 1, records starting in row 2, visible gridlines, and ordinary scrolling without frozen panes. There are no merged report titles or print-page settings. Percentages use Excel percentage values, dates are dates, and money uses two decimals. Currency is not specified by the dataset. Editable charts are on a separate Charts sheet so they do not cover or scroll over the data.

Revenue per booking always divides selected-basis revenue by **all filtered bookings**. Missing recorded payments contribute zero to aggregated revenue, but remain blank in the detail sheet. Payment coverage describes availability of recorded payments, not collection performance. State scores normalize the selected states' measures to 0–100 and apply normalized user weights; equal positive measures contribute 50, and all-zero measures contribute zero. A score at the high threshold belongs to the High band. This is a relative comparison, not a profitability score.

The export forecast excludes partial boundary months and fills missing complete months with zero. It uses the existing seasonal, linear, or average-growth method. Forecast bounds are indicative historical-variation bands, not statistically validated 95% coverage. The original Revenue forecast page retains its existing monthly-history behavior. Negative forecasts are displayed rather than silently clipped.

HTML maps embed Plotly JavaScript and include state results and recorded payment mix; geographic outlines may still require access to Plotly's map resources. The geographic section shows one state map with a **Show state markers** checkbox. The HTML download follows that choice. Markers use approximate state centers because the source has no branch coordinates. Both downloadable files are snapshots: prepare again after changing settings. Data filter or revenue-basis changes clear previous download snapshots.

### Why each export feature exists

| Feature | Purpose and source |
| --- | --- |
| Descriptive Excel tables and charts | Homework 2 C2 asks for spreadsheet exports for descriptive analysis. Category mix and revenue relate to the rental topic in `requirement.png`. |
| Forecast export | Homework 2 C2 asks for predictive analysis; `requirement.png` asks for future revenue estimates. Methods reuse the app's existing forecasts. |
| Date/location/category/search filters | Homework 2 C3 asks for dynamic SQL and controls such as lists and textboxes. The exact controls are implementation choices. |
| Geographic charts | Homework 2 C2 explicitly includes charts on maps. State aggregation and HTML are implementation choices suited to the available data. |
| Weights, score thresholds, conditional formatting | Adopted from the example in `image.png`. The rental topic does not explicitly require a weighted ranking. Booking volume, revenue, and payment coverage are our chosen inputs, not prescribed business KPIs. |
| Payment method pie | Adopted from the example in `image1.png`; not expressly required by the rental-topic brief. It describes recorded transactions only. |
| Summary, Settings, and optional booking details | Added to explain and audit the exported numbers; these exact sheets were not requested. |
| Presentation guide | Added for C4's source/data/presentation deliverable. |

The reference application's exact methods, sheet names, API, and intermediate JSON are examples rather than wording in the supplied grading grid. This app uses Python forecasting and HTML maps; it does not claim to implement MapPoint or that reference application's local HTTP API/JSON pipeline. The export page does not currently export the existing profitability, customer-profile, or price-impact pages; the rental-topic brief requires those analyses in the app, and the grading grid does not specify an export for every page.

### Frontend and service boundaries

- `frontend/exports.py` owns export controls, tables, charts, and independent fragment refreshes.
- `frontend/maps.py` builds geographic figures and fills `frontend/templates/map.html`.
- `frontend/assets/sidebar.css` contains sidebar styling loaded by `app.py`.
- `services/exports.py` owns parameterized filtering, cached data aggregation, scoring, and forecast preparation; it contains no rendering calls.
- `services/workbook.py` writes Excel files directly row by row with bounded writer memory.
- `views/exports.py` connects the page registry to the frontend. The other `views/` files remain Streamlit page renderers.
- `exporters.py` preserves compatibility imports for the report builders.
- `tests/test_exports.py` checks source-total reconciliation, forecast boundaries, score ranges, and Excel values/types/charts. Run `python -m unittest discover -s tests -v`.


## Run locally

Run these commands from this project directory. On Linux:

```bash
python3 -m venv .venv
source .venv/bin/activate
python -m pip install -r requirements.txt
python manage.py
```

You can also pass Streamlit options through the launcher, for example `python manage.py --server.port 8502`.

The checked-in `data/carrental.db` is ready to use. If you need to rebuild it from the SQL source, run:

```bash
python build_db.py
python generate_demographics.py
```

**Rebuilding the database replaces `data/carrental.db`.** Run the demographics generator again afterward; it recreates the generated customer data. Both scripts resolve their paths relative to their own location and can be called by absolute script path from another working directory.

If `python` is not available on your system, activate `.venv` first or use `python3` for the scripts. To start without activating the environment, run `./.venv/bin/python manage.py`.

## Dashboard pages

1. **Rental mix** — booking counts and category shares; filter by year and drill into models.
2. **Profitability** — revenue, maintenance costs, profit, and margin by category and year.
3. **Customer profile** — rental category by age, membership, generated income band, education, or marital status.
4. **Revenue forecast** — historical monthly revenue plus a selectable forecast horizon and method.
5. **Price impact** — scenario comparison for price changes and a user-selected demand-elasticity assumption.
6. **Exports** — interactive filters, descriptive and predictive previews, state score controls, Excel workbook download, and interactive map HTML download.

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
git add .gitignore README.md EXPLICATII.md PRESENTATION.md manage.py app.py db.py models.py serializers.py forecasting.py exporters.py urls.py build_db.py generate_demographics.py requirements.txt views frontend services tests data
git commit -m "Add car rental decision support app"
git branch -M main
git remote add origin https://github.com/YOUR-USERNAME/YOUR-REPOSITORY.git
git push -u origin main
```

Create an empty repository on GitHub first, then replace the example remote URL with its URL. Do not upload `.venv/`, Python cache files, or personal credentials. `.gitignore` excludes the environment, caches, and local Streamlit secrets. Keep both the SQL source and `carrental.db` in the repository: the database makes the app ready immediately, while the SQL source lets someone rebuild it.
