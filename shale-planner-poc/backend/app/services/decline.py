from __future__ import annotations

from dataclasses import dataclass

import numpy as np
import pandas as pd


@dataclass
class DeclineFitResult:
    method: str
    fallback_used: bool
    qi: float
    decline_rate_monthly: float
    fitted_observed: np.ndarray


def _safe_positive(values: np.ndarray) -> np.ndarray:
    return np.where(values > 0, values, np.nan)


def fit_exponential_decline(oil_series: pd.Series) -> DeclineFitResult:
    """
    Simple and robust decline fit.

    Primary method: log-linear regression for exponential decline:
    q(t) = qi * exp(-d * t)

    Fallback: median empirical month-over-month decline when regression is unstable.
    """
    y_raw = oil_series.astype(float).to_numpy()
    y = np.clip(y_raw, a_min=0, a_max=None)

    if len(y) == 0:
        return DeclineFitResult(
            method="empty",
            fallback_used=True,
            qi=0.0,
            decline_rate_monthly=0.05,
            fitted_observed=np.array([]),
        )

    t = np.arange(len(y), dtype=float)
    positive_mask = y > 0

    if positive_mask.sum() >= 4:
        t_pos = t[positive_mask]
        y_pos = y[positive_mask]
        try:
            slope, intercept = np.polyfit(t_pos, np.log(y_pos), deg=1)
            decline = float(np.clip(-slope, 0.001, 0.35))
            qi = float(max(np.exp(intercept), 1e-6))

            fitted = qi * np.exp(-decline * t)
            return DeclineFitResult(
                method="log_linear_exponential",
                fallback_used=False,
                qi=qi,
                decline_rate_monthly=decline,
                fitted_observed=fitted,
            )
        except Exception:  # noqa: BLE001
            pass

    ratios = []
    for i in range(1, len(y)):
        prev = y[i - 1]
        curr = y[i]
        if prev > 0 and curr > 0:
            ratios.append(curr / prev)

    if ratios:
        median_ratio = float(np.median(ratios))
        median_ratio = float(np.clip(median_ratio, 0.65, 0.99))
        decline = float(-np.log(median_ratio))
    else:
        decline = 0.06

    qi = float(np.nanmax(_safe_positive(y))) if np.isfinite(np.nanmax(_safe_positive(y))) else float(max(y))
    if not np.isfinite(qi) or qi <= 0:
        qi = float(max(np.mean(y), 1.0))

    fitted = qi * np.exp(-decline * t)
    return DeclineFitResult(
        method="empirical_fallback",
        fallback_used=True,
        qi=qi,
        decline_rate_monthly=decline,
        fitted_observed=fitted,
    )


def forecast_exponential(q_start: float, decline_rate_monthly: float, months: int) -> np.ndarray:
    if months <= 0:
        return np.array([], dtype=float)
    q_start = max(float(q_start), 0.0)
    d = float(np.clip(decline_rate_monthly, 0.001, 0.45))
    t = np.arange(1, months + 1, dtype=float)
    return q_start * np.exp(-d * t)


def forecast_from_observed_tail(oil_series: pd.Series, decline_rate_monthly: float, months: int) -> np.ndarray:
    if len(oil_series) == 0:
        return np.zeros(months, dtype=float)

    # Start from the latest observed positive rate. If all zeros, use 0.
    positive = oil_series[oil_series > 0]
    q0 = float(positive.iloc[-1]) if not positive.empty else 0.0
    return forecast_exponential(q0, decline_rate_monthly, months)
