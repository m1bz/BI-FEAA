"""Shared monthly revenue forecasting methods and dynamic uncertainty bounds."""

import numpy as np
import pandas as pd

CONFIDENCE_Z = {
    "No band": 0.0,
    "80%": 1.2816,
    "90%": 1.6449,
    "95%": 1.96,
    "99%": 2.5758,
}


def full_month_history(history, start, end):
    """Exclude partial months at the bounds and fill missing full months with zero."""
    first, last = pd.Period(start, freq="M"), pd.Period(end, freq="M")
    if start.day != 1:
        first += 1
    if end != last.end_time.date():
        last -= 1
    months = pd.period_range(first, last, freq="M").astype(str) if first <= last else []
    return history.set_index("month").reindex(
        pd.Index(months, name="month"), fill_value=0,
    ).reset_index()


def available_methods(month_count):
    methods = ["Linear trend", "Average growth"]
    return ["Seasonal", *methods] if month_count >= 12 else methods


def prepare_monthly_series(history):
    """Return a complete monthly revenue series, filling missing months."""
    series = (
        history.set_index(pd.PeriodIndex(history.month, freq="M"))
        .revenue.astype(float)
        .asfreq("M")
    )
    return series.fillna(0)


def forecast_monthly(
    series,
    horizon,
    method,
    confidence="95%",
    scale_with_horizon=True,
):
    """Return monthly forecasts with configurable confidence bounds."""
    if confidence not in CONFIDENCE_Z:
        raise ValueError(f"Unknown confidence level: {confidence}")
    if method == "Seasonal":
        prior_year = series.iloc[-24:-12].sum() if len(series) >= 24 else 0
        growth = series.tail(12).sum() / prior_year - 1 if prior_year else 0
        seasonal_pattern = series.tail(12) if len(series) >= 12 else series.tail(1)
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
            .replace([float("inf"), -float("inf")], np.nan)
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
    base_std = float(residual.std()) if len(residual) > 1 else 0.0
    z_score = CONFIDENCE_Z[confidence]
    bands = [
        z_score * base_std * (np.sqrt(step) if scale_with_horizon else 1.0)
        for step in range(1, horizon + 1)
    ]
    return pd.DataFrame({
        "month": dates,
        "forecast_revenue": values,
        "lower_bound": [value - band for value, band in zip(values, bands)],
        "upper_bound": [value + band for value, band in zip(values, bands)],
    })


def forecast_backtest(series, method):
    """Measure absolute prediction error on the latest months held out of training."""
    min_training = 12 if method == "Seasonal" or len(series) >= 15 else 6
    months = min(12, len(series) - min_training)
    if months < 3:
        return None
    historical = series.iloc[-months:]
    predicted = forecast_monthly(series.iloc[:-months], months, method).forecast_revenue
    return {
        "mae": float(np.abs(historical.to_numpy() - predicted.to_numpy()).mean()),
        "start": str(historical.index[0]),
        "end": str(historical.index[-1]),
    }


def backtest_description(result):
    if result is None:
        return "Too few complete months for a historical error check."
    return (
        f"Historical MAE ({result['start']} to {result['end']}) "
        f"{result['mae']:,.2f} per month in source units."
    )
