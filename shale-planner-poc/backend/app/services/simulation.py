from __future__ import annotations

from dataclasses import dataclass
from typing import Any

import numpy as np
import pandas as pd

from app.services.data_loader import DataRepository
from app.services.decline import fit_exponential_decline, forecast_exponential, forecast_from_observed_tail
from app.services.interference import compute_impacts
from app.utils.geo import haversine_m
from app.utils.time_series import month_starts, next_month_start

if False:  # pragma: no cover
    from app.services.model_inference import ModelManager


@dataclass
class ComparableEstimate:
    qi: float
    decline_rate_monthly: float
    comparables_used: int
    source: str


SEARCH_RADIUS_M = 8_000


def build_lease_decline_catalog(repo: DataRepository) -> pd.DataFrame:
    rows: list[dict[str, float | str]] = []
    leases = repo.get_leases()

    for _, lease in leases.iterrows():
        lease_id = str(lease["lease_id"])
        series = repo.get_lease_production(lease_id)["oil_volume_bbl"]
        fit = fit_exponential_decline(series)
        rows.append(
            {
                "lease_id": lease_id,
                "lease_name": str(lease["lease_name"]),
                "latitude": float(lease["latitude"]),
                "longitude": float(lease["longitude"]),
                "qi": float(fit.qi),
                "decline_rate_monthly": float(fit.decline_rate_monthly),
            }
        )

    return pd.DataFrame(rows)


def estimate_new_well_from_comparables(
    repo: DataRepository,
    latitude: float,
    longitude: float,
    lateral_length_ft: float,
    search_radius_m: float = SEARCH_RADIUS_M,
) -> ComparableEstimate:
    catalog = build_lease_decline_catalog(repo)
    if catalog.empty:
        return ComparableEstimate(qi=500.0, decline_rate_monthly=0.06, comparables_used=0, source="default")

    catalog = catalog.copy()
    catalog["distance_m"] = catalog.apply(
        lambda row: haversine_m(latitude, longitude, float(row["latitude"]), float(row["longitude"])),
        axis=1,
    )

    nearby = catalog[catalog["distance_m"] <= search_radius_m].sort_values("distance_m")

    if len(nearby) >= 3:
        selected = nearby.head(8)
        qi = float(selected["qi"].median())
        decline = float(selected["decline_rate_monthly"].median())
        source = "nearby_median"
        used = len(selected)
    else:
        qi = float(catalog["qi"].median())
        decline = float(catalog["decline_rate_monthly"].median())
        source = "global_median_fallback"
        used = int(len(nearby))

    lateral_factor = float(np.clip(lateral_length_ft / 7500.0, 0.6, 1.5))
    qi_adjusted = qi * lateral_factor

    return ComparableEstimate(
        qi=max(qi_adjusted, 10.0),
        decline_rate_monthly=float(np.clip(decline, 0.01, 0.3)),
        comparables_used=used,
        source=source,
    )


def decline_rate_for_point(repo: DataRepository, latitude: float, longitude: float) -> float:
    catalog = build_lease_decline_catalog(repo)
    if catalog.empty:
        return 0.07

    catalog = catalog.copy()
    catalog["distance_m"] = catalog.apply(
        lambda row: haversine_m(latitude, longitude, float(row["latitude"]), float(row["longitude"])),
        axis=1,
    )

    nearby = catalog.loc[catalog["distance_m"] <= SEARCH_RADIUS_M]
    if len(nearby) >= 3:
        return float(np.clip(nearby["decline_rate_monthly"].median(), 0.01, 0.30))

    return float(np.clip(catalog["decline_rate_monthly"].median(), 0.01, 0.30))


def curve_from_12mo_prediction(predicted_12mo_oil: float, decline_rate_monthly: float, months_forecast: int) -> np.ndarray:
    pred12 = max(float(predicted_12mo_oil), 0.0)
    if pred12 <= 0:
        return np.zeros(months_forecast, dtype=float)

    d = float(np.clip(decline_rate_monthly, 0.001, 0.35))

    t12 = np.arange(1, 13, dtype=float)
    shape_sum_12 = float(np.sum(np.exp(-d * t12)))
    if shape_sum_12 <= 0:
        return np.zeros(months_forecast, dtype=float)

    q0 = pred12 / shape_sum_12

    t = np.arange(1, months_forecast + 1, dtype=float)
    return q0 * np.exp(-d * t)


def estimate_new_well_12mo(
    repo: DataRepository,
    model_manager: "ModelManager | None",
    latitude: float,
    longitude: float,
    lateral_length_ft: float,
) -> dict[str, Any]:
    lateral_factor = float(np.clip(lateral_length_ft / 7500.0, 0.6, 1.5))

    if model_manager is not None and model_manager.has_model:
        try:
            pred = model_manager.predict_point(latitude=latitude, longitude=longitude)
            adjusted_pred12 = float(pred.predicted_12mo_oil) * lateral_factor
            return {
                "predicted_12mo_oil": max(adjusted_pred12, 0.0),
                "source": "ml_model",
                "used_ml_model": True,
                "features_used": pred.features_used,
                "comparables_used": 0,
                "comparables_source": "ml_model",
            }
        except Exception:  # noqa: BLE001
            pass

    fallback = estimate_new_well_from_comparables(
        repo,
        latitude=latitude,
        longitude=longitude,
        lateral_length_ft=lateral_length_ft,
    )
    analog_curve_12 = forecast_exponential(fallback.qi, fallback.decline_rate_monthly, 12)

    return {
        "predicted_12mo_oil": float(analog_curve_12.sum()),
        "source": "analog_fallback",
        "used_ml_model": False,
        "features_used": None,
        "comparables_used": fallback.comparables_used,
        "comparables_source": fallback.source,
    }


def build_baseline_forecasts(repo: DataRepository, months_forecast: int) -> tuple[dict[str, np.ndarray], np.ndarray]:
    baseline_forecasts: dict[str, np.ndarray] = {}
    for lease_id in repo.list_lease_ids():
        prod = repo.get_lease_production(lease_id)
        fit = fit_exponential_decline(prod["oil_volume_bbl"])
        baseline_forecasts[lease_id] = forecast_from_observed_tail(
            prod["oil_volume_bbl"],
            decline_rate_monthly=fit.decline_rate_monthly,
            months=months_forecast,
        )

    baseline_total = (
        np.sum(np.array(list(baseline_forecasts.values())), axis=0)
        if baseline_forecasts
        else np.zeros(months_forecast)
    )
    return baseline_forecasts, baseline_total


def simulate_scenario(
    repo: DataRepository,
    model_manager: "ModelManager | None",
    latitude: float,
    longitude: float,
    lateral_length_ft: float,
    interference_radius_m: float,
    penalty_strength: float,
    months_forecast: int,
) -> dict:
    leases = repo.get_leases()

    baseline_forecasts, baseline_total = build_baseline_forecasts(repo, months_forecast)

    prediction = estimate_new_well_12mo(
        repo,
        model_manager=model_manager,
        latitude=latitude,
        longitude=longitude,
        lateral_length_ft=lateral_length_ft,
    )

    decline_rate = decline_rate_for_point(repo, latitude=latitude, longitude=longitude)
    base_new_well = curve_from_12mo_prediction(
        predicted_12mo_oil=prediction["predicted_12mo_oil"],
        decline_rate_monthly=decline_rate,
        months_forecast=months_forecast,
    )

    impacts = compute_impacts(
        leases,
        latitude=latitude,
        longitude=longitude,
        radius_m=interference_radius_m,
        penalty_strength=penalty_strength,
    )

    interference_score = float(sum(float(item["penalty_factor"]) for item in impacts))
    total_new_well_penalty = min(0.6, interference_score)
    adjusted_new_well = base_new_well * (1.0 - total_new_well_penalty)

    adjusted_baseline_per_lease = {lease_id: values.copy() for lease_id, values in baseline_forecasts.items()}
    for impact in impacts:
        lease_id = str(impact["lease_id"])
        if lease_id not in adjusted_baseline_per_lease:
            continue
        lease_penalty = min(0.7, float(impact["penalty_factor"]))
        adjusted_baseline_per_lease[lease_id] = adjusted_baseline_per_lease[lease_id] * (1.0 - lease_penalty)

    adjusted_baseline_total = (
        np.sum(np.array(list(adjusted_baseline_per_lease.values())), axis=0)
        if adjusted_baseline_per_lease
        else np.zeros(months_forecast)
    )

    scenario_total = adjusted_baseline_total + adjusted_new_well

    first_forecast_month = next_month_start(repo.latest_production_date())
    months = month_starts(first_forecast_month, months_forecast)

    def _series(values: np.ndarray) -> list[dict[str, float | str]]:
        return [
            {
                "date": months[i].isoformat(),
                "oil_volume_bbl": float(values[i]),
            }
            for i in range(len(values))
        ]

    return {
        "new_well_forecast": _series(adjusted_new_well),
        "baseline_total_forecast": _series(baseline_total),
        "scenario_total_forecast": _series(scenario_total),
        "impacted_leases": impacts,
        "new_well_prediction": {
            "predicted_12mo_oil": float(prediction["predicted_12mo_oil"]),
            "source": str(prediction["source"]),
            "used_ml_model": bool(prediction["used_ml_model"]),
            "features_used": prediction["features_used"],
        },
        "summary": {
            "cumulative_new_well_bbl": float(adjusted_new_well.sum()),
            "cumulative_baseline_bbl": float(baseline_total.sum()),
            "cumulative_scenario_bbl": float(scenario_total.sum()),
            "cumulative_delta_bbl": float(scenario_total.sum() - baseline_total.sum()),
            "impacted_lease_count": len(impacts),
            "comparables_used": int(prediction["comparables_used"]),
            "comparables_source": str(prediction["comparables_source"]),
            "predicted_12mo_oil": float(prediction["predicted_12mo_oil"]),
            "interference_score": interference_score,
            "decline_rate_monthly_assumed": float(decline_rate),
        },
    }
