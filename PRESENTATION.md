# Project presentation — Car Rental Decision Support

This five-slide outline is designed for a short project demonstration. Use the app while presenting slides 3 and 4.

## Slide 1 — The decision problem

**On the slide:** *Car Rental Decision Support: turning rental records into operational and pricing insight.*

**Say:** “This project turns a 100,000-booking rental dataset into a dashboard for comparing vehicle demand, revenue, customer profiles, future revenue, and price scenarios. The intended audience is a rental manager deciding where to focus fleet, pricing, or customer analysis.”

## Slide 2 — Data and analytical approach

**On the slide:** SQLite data flow: source SQL → SQLite database → analytical SQL views → Streamlit views & export services.

**Say:** “The app uses SQLite and parameterized queries. Users can switch dynamically between recorded payments and multiple rate-based revenue models—daily net, daily gross, weekly+daily net, or daily net with insurance—with live payment coverage computed directly from the database. Income, education, and marital status are synthetic additions and are clearly marked.”

## Slide 3 — Explore the dashboard

**On the slide:** Rental mix, Profitability, Customer profile, Revenue forecast, Price impact.

**Demonstrate:** Switch the revenue basis, filter a page, drill from a rental category into its models, adjust the forecast category and confidence band (`80%`/`90%`/`95%`/`99%`/`No band`), or choose a baseline year in Price impact.

**Say:** “Each page targets one decision question without hard-coded years or fixed forecast bands. Interactive filters and chart selection let a user move from a high-level result to a group or model without writing SQL.”

## Slide 4 — Exports & reporting

**On the slide:** Filters → previews → Excel workbook + interactive HTML map + PDF summary.

**Demonstrate:** Open “Exports.” Choose a date range, state, and category. Show the summary, forecast error, and dynamic confidence band. Prepare the workbook, the map, and the PDF summary. Use advanced state scoring if you want to demonstrate user-defined weights and thresholds.

**Say:** “The workbook starts with the filtered overview and provides the underlying analysis. The interactive map carries the same filters and revenue basis. The printable PDF brings the selected metrics, category chart, and outlook together.”

## Slide 5 — Interpretation and limitations

**On the slide:** Observed vs estimated revenue; synthetic demographics; illustrative forecast and price scenario; geographic precision.

**Say:** “The sample has payment records for only a subset of bookings, so recorded revenue is incomplete. Estimated models are rate-based calculations, not proof of money received. Forecast intervals are indicative, the price scenario uses a user-entered demand change, and added demographic fields are synthetic. The source has city and state names but no branch coordinates; map markers therefore use approximate state centers.”

**Close:** “The project provides an inspectable path from source data to interactive analysis and downloadable reports, while labeling assumptions so the results are not mistaken for observed facts.”

## Submission checklist

- Application entry point and core modules: `app.py`, `models.py`, `forecasting.py`.
- Dashboard views, export services, and static assets: `views/`, `services/`, `assets/`.
- Data build & validation scripts: `build_db.py`, `generate_demographics.py`, `tests/`.
- Data source and ready-to-run database: `data/car-rental-sample-database-100k-v2-postgres.sql`, `data/carrental.db`.
- Documentation: `README.md`, `EXPLICATII.md`, `PRESENTATION.md`.
