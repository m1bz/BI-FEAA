"""Unit tests for dynamic forecast bounds, flexible models, and view calculations."""

import unittest

import pandas as pd

from forecasting import forecast_monthly
from models import booking_payment_coverage, ensure_views, where_clause, years
from views.price_impact import compute_price_scenario
from views.profitability import compute_profitability
from views.revenue_forecast import apply_custom_margins


class CoreLogicTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        ensure_views()

    def test_dynamic_forecast_confidence_bounds(self):
        idx = pd.period_range("2024-01", periods=15, freq="M")
        series = pd.Series([100.0 + (i % 3) * 15.0 + i * 2.0 for i in range(15)], index=idx)

        f_80 = forecast_monthly(series, 4, "Linear trend", confidence="80%", scale_with_horizon=False)
        f_95 = forecast_monthly(series, 4, "Linear trend", confidence="95%", scale_with_horizon=False)
        f_99 = forecast_monthly(series, 4, "Linear trend", confidence="99%", scale_with_horizon=False)
        f_none = forecast_monthly(series, 4, "Linear trend", confidence="No band")

        width_80 = (f_80.upper_bound - f_80.lower_bound).iloc[0]
        width_95 = (f_95.upper_bound - f_95.lower_bound).iloc[0]
        width_99 = (f_99.upper_bound - f_99.lower_bound).iloc[0]

        self.assertLess(width_80, width_95)
        self.assertLess(width_95, width_99)
        self.assertTrue((f_none.upper_bound == f_none.forecast_revenue).all())
        self.assertTrue((f_none.lower_bound == f_none.forecast_revenue).all())

    def test_horizon_scaling_widens_bounds(self):
        idx = pd.period_range("2024-01", periods=12, freq="M")
        series = pd.Series([100.0, 120.0, 110.0, 130.0] * 3, index=idx)
        scaled = forecast_monthly(series, 4, "Linear trend", confidence="95%", scale_with_horizon=True)
        constant = forecast_monthly(series, 4, "Linear trend", confidence="95%", scale_with_horizon=False)

        scaled_widths = scaled.upper_bound - scaled.lower_bound
        const_widths = constant.upper_bound - constant.lower_bound

        self.assertAlmostEqual(scaled_widths.iloc[0], const_widths.iloc[0], places=6)
        self.assertGreater(scaled_widths.iloc[3], scaled_widths.iloc[0])
        self.assertAlmostEqual(scaled_widths.iloc[3], const_widths.iloc[0] * 2.0, places=6)

    def test_dynamic_db_helpers(self):
        paid, total, pct = booking_payment_coverage()
        self.assertEqual(total, 100000)
        self.assertEqual(paid, 35000)
        self.assertAlmostEqual(pct, 35.0, places=2)
        self.assertEqual(years(), [2021, 2022, 2023, 2024, 2025])

        clause, params = where_clause({"year": 2025, "category": "All", "unknown": "x"})
        self.assertEqual(clause, " WHERE year = ?")
        self.assertEqual(params, [2025])

    def test_profitability_and_price_scenario_helpers(self):
        rev = pd.DataFrame({"category": ["SUV", "Economy"], "bookings": [10, 20], "revenue": [1000.0, 0.0]})
        costs = pd.DataFrame({"category": ["SUV"], "cost": [250.0]})
        prof = compute_profitability(rev, costs)
        suv = prof[prof.category == "SUV"].iloc[0]
        econ = prof[prof.category == "Economy"].iloc[0]
        self.assertAlmostEqual(suv.profit, 750.0)
        self.assertAlmostEqual(suv.margin_pct, 75.0)
        self.assertTrue(pd.isna(econ.margin_pct))

        scen = compute_price_scenario(pd.DataFrame({"category": ["SUV"], "baseline": [1000.0]}), 0.10, -0.08)
        self.assertAlmostEqual(scen.scenario.iloc[0], 1012.0)
        self.assertAlmostEqual(scen.delta_pct.iloc[0], 1.2)

    def test_apply_custom_margins_handles_asymmetric_and_negative_values(self):
        forecast_df = pd.DataFrame({
            "month": ["2026-01", "2026-02"],
            "forecast_revenue": [100.0, -50.0],
            "lower_bound": [0.0, 0.0],
            "upper_bound": [0.0, 0.0],
        })
        margined = apply_custom_margins(forecast_df, 10.0, 20.0)
        self.assertAlmostEqual(margined.lower_bound.iloc[0], 90.0)
        self.assertAlmostEqual(margined.upper_bound.iloc[0], 120.0)
        self.assertAlmostEqual(margined.lower_bound.iloc[1], -55.0)
        self.assertAlmostEqual(margined.upper_bound.iloc[1], -40.0)


if __name__ == "__main__":
    unittest.main()
