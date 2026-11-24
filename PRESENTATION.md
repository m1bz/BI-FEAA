# Project presentation — Car Rental Decision Support

This five-slide outline is designed for a short project demonstration. Use the app while presenting slides 3 and 4.

## Slide 1 — The decision problem

**On the slide:** *Car Rental Decision Support: turning rental records into operational and pricing insight.*

**Say:** “This project turns a 100,000-booking rental dataset into a dashboard for comparing vehicle demand, revenue, customer profiles, future revenue, and price scenarios. The intended audience is a rental manager deciding where to focus fleet, pricing, or customer analysis.”

## Slide 2 — Data and analytical approach

**On the slide:** SQLite data flow: source SQL → SQLite database → analytical SQL views → Streamlit analyses and exports.

**Say:** “The app uses SQLite and parameterized queries. Recorded revenue sums the payment records that exist. Estimated revenue applies the daily category rate, rental duration, and booking discount to every booking. They answer different questions, so the app labels the selected basis. Income, education, and marital status are synthetic additions and are clearly marked.”

## Slide 3 — Explore the dashboard

**On the slide:** Rental mix, Profitability, Customer profile, Revenue forecast, Price impact.

**Demonstrate:** Filter a page, drill from a rental category into its models, choose a customer group, then show the forecast or price scenario.

**Say:** “Each page targets one decision question. Interactive filters and chart selection let a user move from a high-level result to a group or model without writing SQL.”

## Slide 4 — Homework 2 exports

**On the slide:** Filters → previews → Excel workbook + interactive HTML maps.

**Demonstrate:** Open “Exports.” Choose a date range, state or branch, and category. Adjust the score weights and thresholds, then prepare and download Excel and HTML separately. Individual booking details are optional in Excel.

**Say:** “The Excel workbook contains filtered summaries, monthly and category analysis, state scores, recorded payment methods, the forecast, booking details, settings, and native charts. Weights are normalized to a 100-point score, and the selected thresholds color the state results. The HTML report contains one colored state map with optional size-scaled markers, and a payment-method composition chart.”

## Slide 5 — Interpretation and limitations

**On the slide:** Observed vs estimated revenue; synthetic demographics; illustrative forecast and price scenario; geographic precision.

**Say:** “The sample has payment records for only a subset of bookings, so recorded revenue is incomplete. Estimated revenue is a rate-based calculation, not proof of money received. Forecast intervals are indicative, the price elasticity is a user assumption, and added demographic fields are synthetic. The source has city and state names but no branch coordinates; map markers therefore use approximate state centers.”

**Close:** “The project provides an inspectable path from source data to interactive analysis and downloadable reports, while labeling assumptions so the results are not mistaken for observed facts.”

## Submission checklist

- Project source: Python files and `views/`.
- Data source: `data/car-rental-sample-database-100k-v2-postgres.sql`.
- Ready-to-run data: `data/carrental.db`.
- Run instructions and code guide: `README.md`.
- Presentation outline: this file.
