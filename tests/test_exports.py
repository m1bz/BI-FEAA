"""Business reconciliation and Excel semantic regression checks."""

from contextlib import closing
from datetime import date
from io import BytesIO
import sqlite3
import unittest
from xml.etree import ElementTree as ET
from zipfile import ZipFile

import pandas as pd

from models import DB_PATH, REVENUE_BASES, ensure_views
from services.exports import (
    analysis,
    data_version,
    prediction,
    score_states,
    workbook_tables,
)
from services.maps import build_map_html, make_state_map
from services.workbook import build_excel_workbook

NS = {"s": "http://schemas.openxmlformats.org/spreadsheetml/2006/main"}
FILTERS = (date(2021, 1, 1), date(2025, 12, 31), (), (), (), "")


class ExportBusinessTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        ensure_views()

    def test_reconciles_source_payments_and_counts(self):
        with closing(sqlite3.connect(DB_PATH)) as con:
            count = con.execute("SELECT COUNT(*) FROM bookings").fetchone()[0]
            paid, total = con.execute(
                "SELECT COUNT(*),SUM(amount) FROM payments"
            ).fetchone()
        b = analysis(FILTERS, "recorded_revenue", data_version())
        self.assertEqual(b["bookings"], count)
        self.assertEqual(b["paid_bookings"], paid)
        self.assertAlmostEqual(b["revenue"], total, places=5)
        for field in ["monthly", "categories", "states"]:
            self.assertEqual(int(b[field].bookings.sum()), count)
            self.assertAlmostEqual(float(b[field].revenue.sum()), total, places=5)
            self.assertTrue(
                (
                    (
                        b[field].average_revenue_per_booking * b[field].bookings
                        - b[field].revenue
                    ).abs()
                    < 1e-7
                ).all()
            )
        self.assertAlmostEqual(b["payments"].amount.sum(), total, places=5)

    def test_all_flexible_revenue_bases_work(self):
        version = data_version()
        totals = {
            basis: analysis(FILTERS, basis, version)["revenue"]
            for basis in REVENUE_BASES
        }
        self.assertGreater(totals["est_gross_revenue"], totals["est_revenue"])
        self.assertGreater(totals["est_total_with_insurance"], totals["est_revenue"])
        self.assertGreater(totals["est_weekly_revenue"], 0)
        self.assertGreater(totals["recorded_revenue"], 0)

    def test_basis_and_forecast_boundaries(self):
        b = analysis(FILTERS, "est_revenue", data_version())
        self.assertEqual(len(b["forecast_history"]), 60)
        partial = (date(2025, 1, 15), date(2025, 3, 10), ("AZ",), (), (), "")
        b = analysis(partial, "est_revenue", data_version())
        self.assertEqual(b["forecast_history"].month.tolist(), ["2025-02"])
        for method in ["Seasonal", "Linear trend", "Average growth"]:
            f = prediction(b["forecast_history"], method, 3, confidence="90%", scale_with_horizon=True)
            self.assertEqual(f.month.iloc[0], "2025-03")
            self.assertEqual(len(f), 3)
            self.assertEqual(list(f.columns), ["month", "forecast_revenue", "lower_bound", "upper_bound"])
        empty = analysis(
            (*FILTERS[:-1], "no-such-city-123"), "recorded_revenue", data_version()
        )
        self.assertEqual(empty["bookings"], 0)

    def test_score_and_workbook_values(self):
        b = analysis(FILTERS, "recorded_revenue", data_version())
        scores, _, _ = score_states(b["states"], 40, 40, 20, 40, 70)
        self.assertTrue(scores.score.between(0, 100).all())
        f = prediction(b["forecast_history"], "Seasonal", 12, confidence="90%")
        tables = workbook_tables(
            b,
            scores,
            f,
            {"Revenue basis": "Recorded payments"},
            FILTERS,
            data_version(),
            False,
        )
        raw = build_excel_workbook(tables, 40, 70, confidence="90%")
        with ZipFile(BytesIO(raw)) as z:
            workbook = z.read("xl/workbook.xml").decode()
            self.assertNotIn("Booking Detail", workbook)
            summary = ET.fromstring(z.read("xl/worksheets/sheet1.xml"))

            def number(cell):
                return float(summary.find(f'.//s:c[@r="{cell}"]/s:v', NS).text)

            self.assertEqual(number("A2"), 100000)
            self.assertEqual(number("B2"), 35000)
            self.assertAlmostEqual(number("E2"), 0.35)
            style = summary.find('.//s:c[@r="E2"]', NS).attrib["s"]
            styles = ET.fromstring(z.read("xl/styles.xml"))
            num_format_id = styles.find("s:cellXfs", NS)[int(style)].attrib["numFmtId"]
            custom = {
                f.attrib["numFmtId"]: f.attrib["formatCode"]
                for f in styles.find("s:numFmts", NS)
            }
            self.assertEqual(custom[num_format_id], "0.0%")
            forecast_sheet = ET.fromstring(z.read("xl/worksheets/sheet6.xml"))
            self.assertEqual(
                len(forecast_sheet.findall(".//s:row", NS)), 73
            )  # header+72 months
            self.assertEqual(
                len(
                    [
                        n
                        for n in z.namelist()
                        if n.startswith("xl/charts/chart") and n.endswith(".xml")
                    ]
                ),
                3,
            )
            for name in z.namelist():
                if name.endswith(".xml"):
                    root = ET.fromstring(z.read(name))
                    if name.startswith("xl/worksheets/sheet"):
                        self.assertIsNone(root.find(".//s:pane", NS))
                        self.assertIsNone(root.find("s:mergeCells", NS))
                        view = root.find("s:sheetViews/s:sheetView", NS)
                        self.assertNotEqual(view.attrib.get("showGridLines"), "0")
                        self.assertIn(view.attrib.get("view", "normal"), ["normal"])
                        self.assertIsNone(root.find("s:pageSetup", NS))

    def test_optional_detail_dates_and_missing_payment(self):
        selected = (date(2025, 1, 1), date(2025, 1, 31), ("AZ",), (), (), "")
        b = analysis(selected, "est_revenue", data_version())
        scores, *_ = score_states(b["states"], 40, 40, 20, 40, 70)
        forecast = prediction(b["forecast_history"], "Linear trend", 2, confidence="No band")
        tables = workbook_tables(
            b,
            scores,
            forecast,
            {"Literal filter": "=1+1"},
            selected,
            data_version(),
            True,
        )
        with ZipFile(BytesIO(build_excel_workbook(tables, 40, 70, confidence="No band"))) as z:
            detail = ET.fromstring(z.read("xl/worksheets/sheet8.xml"))
            rows = detail.findall(".//s:sheetData/s:row", NS)[1:]
            self.assertEqual(len(rows), b["bookings"])
            self.assertIsNotNone(rows[0].find('s:c[@r="B2"]/s:v', NS))
            self.assertEqual(len(detail.findall(".//s:c", NS)) > 0, True)
            self.assertEqual(
                len(
                    ET.fromstring(z.read("xl/worksheets/sheet7.xml")).findall(
                        ".//s:f", NS
                    )
                ),
                0,
            )
            # Missing recorded payments stay blank; estimated revenue is present.
            frame = tables["detail"]
            missing = next(
                i for i, v in enumerate(frame.recorded_revenue) if pd.isna(v)
            )
            cell_row = missing + 2
            recorded_col = chr(ord("A") + frame.columns.get_loc("recorded_revenue"))
            estimated_col = chr(ord("A") + frame.columns.get_loc("est_revenue"))
            self.assertIsNone(
                detail.find(f'.//s:c[@r="{recorded_col}{cell_row}"]/s:v', NS)
            )
            self.assertIsNotNone(
                detail.find(f'.//s:c[@r="{estimated_col}{cell_row}"]/s:v', NS)
            )

    def test_single_map_and_optional_markers(self):
        states = pd.DataFrame({"state": ["AZ", "CA"], "bookings": [10, 20], "revenue": [100., 300.]})
        payments = pd.DataFrame({"payment_method": ["Credit card"], "transactions": [2], "amount": [100.]})
        for enabled in [False, True]:
            figure = make_state_map(states, "bookings", enabled)
            self.assertEqual([t.type for t in figure.data], ["choropleth", "scattergeo"] if enabled else ["choropleth"])
            self.assertEqual(list(figure.data[0].z), [10, 20])
            html = build_map_html(figure, payments, "Bookings", states)
            # Exactly one geographic figure and one payment figure in the HTML.
            self.assertEqual(html.count('class="plotly-graph-div"'), 2)
            self.assertNotIn("{{", html)
            if enabled:
                self.assertGreater(figure.data[1].marker.size[1], figure.data[1].marker.size[0])


if __name__ == "__main__":
    unittest.main()
