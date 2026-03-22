from __future__ import annotations

import numpy as np

from app.core.config import Settings
from app.services.data_loader import DataRepository
from app.services.interference import compute_impacts
from app.services.scoring import score_candidate
from app.services.simulation import estimate_new_well_from_comparables
from app.services.decline import forecast_exponential
from app.utils.geo import haversine_m

if False:  # pragma: no cover
    from app.services.model_inference import ModelManager


HARD_MIN_SPACING_M = 600
SOFT_SPACING_M = 2_000


def suggest_best_point(
    repo: DataRepository,
    model_manager: "ModelManager | None",
    settings: Settings,
    bbox: dict,
    interference_radius_m: float,
    penalty_strength: float,
    months_forecast: int,
    num_candidates: int,
) -> dict:
    leases = repo.get_leases()
    rng = np.random.default_rng(seed=26)

    min_lat = float(bbox["min_lat"])
    max_lat = float(bbox["max_lat"])
    min_lon = float(bbox["min_lon"])
    max_lon = float(bbox["max_lon"])

    if min_lat >= max_lat or min_lon >= max_lon:
        raise ValueError("Invalid bounding box. Ensure min values are less than max values.")

    candidates: list[dict] = []

    for _ in range(num_candidates):
        lat = float(rng.uniform(min_lat, max_lat))
        lon = float(rng.uniform(min_lon, max_lon))

        min_distance = min(
            haversine_m(lat, lon, float(row["latitude"]), float(row["longitude"]))
            for _, row in leases.iterrows()
        )

        if min_distance < HARD_MIN_SPACING_M:
            continue

        used_ml_model = False
        estimation_source = "analog_fallback"
        features_used = None
        comparables_used = 0

        if model_manager is not None and model_manager.has_model:
            try:
                pred = model_manager.predict_point(latitude=lat, longitude=lon)
                predicted_12mo_oil = float(pred.predicted_12mo_oil)
                used_ml_model = True
                estimation_source = "ml_model"
                features_used = pred.features_used
            except Exception:  # noqa: BLE001
                predicted_12mo_oil = 0.0
            else:
                comparables_used = 0

        if not used_ml_model:
            analog = estimate_new_well_from_comparables(
                repo,
                latitude=lat,
                longitude=lon,
                lateral_length_ft=7500,
            )
            pred12_curve = forecast_exponential(analog.qi, analog.decline_rate_monthly, 12)
            predicted_12mo_oil = float(pred12_curve.sum())
            comparables_used = analog.comparables_used
            estimation_source = analog.source

        impacts = compute_impacts(
            leases,
            latitude=lat,
            longitude=lon,
            radius_m=interference_radius_m,
            penalty_strength=penalty_strength,
        )

        penalty_sum = float(sum(item["penalty_factor"] for item in impacts))
        total_penalty = float(min(0.7, penalty_sum))

        interference_score = predicted_12mo_oil * total_penalty
        spacing_penalty = predicted_12mo_oil * max(0.0, (SOFT_SPACING_M - min_distance) / SOFT_SPACING_M)

        final_score = score_candidate(
            predicted_12mo_oil=predicted_12mo_oil,
            interference_score=interference_score,
            spacing_penalty=spacing_penalty,
            interference_weight=settings.interference_penalty_weight,
            spacing_weight=settings.spacing_penalty_weight,
        )

        effective = predicted_12mo_oil - (settings.interference_penalty_weight * interference_score)

        candidates.append(
            {
                "latitude": lat,
                "longitude": lon,
                "score": float(final_score),
                "final_score": float(final_score),
                "predicted_12mo_oil": float(predicted_12mo_oil),
                "interference_score": float(interference_score),
                "spacing_penalty": float(spacing_penalty),
                "nearest_distance_m": float(min_distance),
                "estimated_cumulative_bbl": float(predicted_12mo_oil),
                "effective_cumulative_bbl": float(effective),
                "total_penalty_factor": float(total_penalty),
                "comparables_used": int(comparables_used),
                "estimation_source": str(estimation_source),
                "used_ml_model": bool(used_ml_model),
                "features_used": features_used,
            }
        )

    if not candidates:
        raise ValueError("No valid candidates after spacing filter. Widen bbox or lower spacing constraints.")

    candidates.sort(key=lambda c: c["final_score"], reverse=True)
    top_candidates = candidates[:5]

    notes = (
        "Final score = predicted_12mo_oil - "
        f"{settings.interference_penalty_weight} * interference_score - "
        f"{settings.spacing_penalty_weight} * spacing_penalty. "
        "This is a supervised analog-based heuristic, not a true subsurface optimum."
    )

    return {
        "best_point": top_candidates[0],
        "top_candidates": top_candidates,
        "scoring_notes": notes,
        "score_weights": {
            "interference_penalty_weight": float(settings.interference_penalty_weight),
            "spacing_penalty_weight": float(settings.spacing_penalty_weight),
        },
    }
