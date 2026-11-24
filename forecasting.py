"""Shared monthly revenue forecasting methods used by the dashboard and exports."""

import numpy as np
import pandas as pd

from serializers import forecast as serialize_forecast


def prepare_monthly_series(history):
    """Return a complete monthly revenue series, filling missing months."""
    series = (
        history.set_index(pd.PeriodIndex(history.month, freq="M"))
        .revenue.astype(float)
        .asfreq("M")
    )
    return series.interpolate(limit_direction="both")


def forecast_monthly(series, horizon, method):
    """Apply the dashboard's selected method and return forecast plus 95% band."""
    if method == "Seasonal":
        prior_year = series.iloc[-24:-12].sum() if len(series) >= 24 else 0
        growth = series.tail(12).sum() / prior_year - 1 if prior_year else 0
        seasonal_pattern = series.tail(12) if len(series) >= 12 else series
        values = [
            float(seasonal_pattern.iloc[i % len(seasonal_pattern)])
            * (1 + growth) ** (i // 12 + 1)
            for i in range(horizon)
        ]
    elif method == "Linear trend":
        if len(series) > 1:
            indices = range(len(series), len(series) + horizon)
            values = np.polyval(
                np.polyfit(range(len(series)), series.values, 1), indices
            ).tolist()
        else:
            values = [float(series.iloc[-1])] * horizon
    elif method == "Average growth":
        growth = (
            series.pct_change()
            .replace([float("inf"), -float("inf")], pd.NA)
            .dropna()
            .mean()
        )
        growth = 0 if pd.isna(growth) else growth
        values = [
            float(series.iloc[-1]) * (1 + growth) ** (i + 1) for i in range(horizon)
        ]
    else:
        raise ValueError(f"Unknown forecast method: {method}")

    dates = pd.period_range(series.index[-1] + 1, periods=horizon, freq="M").astype(str)
    residual = series.diff().dropna()
    band = 1.96 * float(residual.std()) if len(residual) > 1 else 0
    return serialize_forecast(dates, values, band)
