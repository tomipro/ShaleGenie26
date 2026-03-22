from __future__ import annotations

from dataclasses import dataclass
from typing import Any

import numpy as np
import pandas as pd

from app.core.config import Settings
from app.services.data_loader import DataRepository
from app.services.interference import compute_impacts
from app.services.layout_scoring import (
    compute_new_well_pair_penalties,
    compute_overdevelopment_penalties,
    compute_spacing_penalties,
    score_layout,
)
from app.services.simulation import (
    build_baseline_forecasts,
    curve_from_12mo_prediction,
    decline_rate_for_point,
    estimate_new_well_12mo,
)
from app.utils.geo import haversine_m
from app.utils.time_series import month_starts, next_month_start

if False:  # pragma: no cover
    from app.services.model_inference import ModelManager


MIN_EXISTING_SPACING_M_DEFAULT = 600.0
MAX_TOP_LAYOUTS = 3


@dataclass
class CandidatePoint:
    candidate_id: str
    latitude: float
    longitude: float
    predicted_12mo_oil: float
    base_curve: np.ndarray
    used_ml_model: bool
    estimation_source: str
    nearest_existing_distance_m: float


def _validate_bbox(bbox: dict[str, float]) -> tuple[float, float, float, float]:
    min_lat = float(bbox["min_lat"])
    min_lon = float(bbox["min_lon"])
    max_lat = float(bbox["max_lat"])
    max_lon = float(bbox["max_lon"])

    if min_lat >= max_lat or min_lon >= max_lon:
        raise ValueError("Invalid bounding box. Ensure min values are less than max values.")

    return min_lat, min_lon, max_lat, max_lon


def _predict_candidate(
    repo: DataRepository,
    model_manager: "ModelManager | None",
    latitude: float,
    longitude: float,
    lateral_length_ft: float,
    months_forecast: int,
) -> dict[str, Any]:
    prediction = estimate_new_well_12mo(
        repo,
        model_manager=model_manager,
        latitude=latitude,
        longitude=longitude,
        lateral_length_ft=lateral_length_ft,
    )
    decline_rate = decline_rate_for_point(repo, latitude=latitude, longitude=longitude)
    base_curve = curve_from_12mo_prediction(
        predicted_12mo_oil=float(prediction["predicted_12mo_oil"]),
        decline_rate_monthly=decline_rate,
        months_forecast=months_forecast,
    )

    return {
        "predicted_12mo_oil": float(prediction["predicted_12mo_oil"]),
        "base_curve": base_curve,
        "used_ml_model": bool(prediction["used_ml_model"]),
        "estimation_source": str(prediction["source"]),
    }


def _sample_candidate_pool(
    repo: DataRepository,
    model_manager: "ModelManager | None",
    bbox: dict[str, float],
    candidate_pool_size: int,
    minimum_spacing_m: float,
    months_forecast: int,
    lateral_length_ft: float,
) -> list[CandidatePoint]:
    leases = repo.get_leases()
    min_lat, min_lon, max_lat, max_lon = _validate_bbox(bbox)

    rng = np.random.default_rng(seed=26026)
    candidates: list[CandidatePoint] = []

    min_existing_spacing_m = max(MIN_EXISTING_SPACING_M_DEFAULT, minimum_spacing_m * 0.5)
    attempt_limit = max(candidate_pool_size * 25, 200)
    attempts = 0

    while len(candidates) < candidate_pool_size and attempts < attempt_limit:
        attempts += 1
        lat = float(rng.uniform(min_lat, max_lat))
        lon = float(rng.uniform(min_lon, max_lon))

        nearest_existing_distance_m = min(
            haversine_m(lat, lon, float(row["latitude"]), float(row["longitude"]))
            for _, row in leases.iterrows()
        )
        if nearest_existing_distance_m < min_existing_spacing_m:
            continue

        pred = _predict_candidate(
            repo=repo,
            model_manager=model_manager,
            latitude=lat,
            longitude=lon,
            lateral_length_ft=lateral_length_ft,
            months_forecast=months_forecast,
        )
        if pred["predicted_12mo_oil"] <= 0:
            continue

        candidates.append(
            CandidatePoint(
                candidate_id=f"CAND_{len(candidates) + 1:04d}",
                latitude=lat,
                longitude=lon,
                predicted_12mo_oil=float(pred["predicted_12mo_oil"]),
                base_curve=pred["base_curve"],
                used_ml_model=bool(pred["used_ml_model"]),
                estimation_source=str(pred["estimation_source"]),
                nearest_existing_distance_m=float(nearest_existing_distance_m),
            )
        )

    if len(candidates) < 1:
        raise ValueError("No valid candidate points found. Widen bbox or reduce spacing assumptions.")

    return candidates


def _evaluate_layout(
    layout_candidates: list[CandidatePoint],
    leases_df: pd.DataFrame,
    baseline_forecasts: dict[str, np.ndarray],
    baseline_total: np.ndarray,
    months: list,
    minimum_spacing_m: float,
    interference_radius_m: float,
    penalty_strength: float,
    settings: Settings,
) -> dict[str, Any] | None:
    wells = [
        {
            "candidate_id": c.candidate_id,
            "latitude": c.latitude,
            "longitude": c.longitude,
            "predicted_12mo_oil": c.predicted_12mo_oil,
        }
        for c in layout_candidates
    ]

    spacing_penalty_total, spacing_per_well, spacing_violation = compute_spacing_penalties(
        wells,
        minimum_spacing_m=minimum_spacing_m,
    )
    if spacing_violation:
        return None

    pair_penalty_factor_per_well = compute_new_well_pair_penalties(
        wells,
        radius_m=interference_radius_m,
        penalty_strength=penalty_strength,
    )
    density_penalty_total, density_per_well = compute_overdevelopment_penalties(
        wells,
        leases_df=leases_df,
        radius_m=interference_radius_m,
    )

    impacted_by_lease: dict[str, dict[str, Any]] = {}
    adjusted_new_curves: list[np.ndarray] = []
    per_well_rows: list[dict[str, Any]] = []
    total_interference_score = 0.0
    total_predicted_12mo_oil = float(sum(c.predicted_12mo_oil for c in layout_candidates))

    for candidate in layout_candidates:
        existing_impacts = compute_impacts(
            leases_df=leases_df,
            latitude=candidate.latitude,
            longitude=candidate.longitude,
            radius_m=interference_radius_m,
            penalty_strength=penalty_strength,
        )
        existing_penalty_sum = float(sum(float(item["penalty_factor"]) for item in existing_impacts))
        new_new_penalty_sum = float(pair_penalty_factor_per_well.get(candidate.candidate_id, 0.0))
        total_penalty_factor = float(min(0.85, existing_penalty_sum + new_new_penalty_sum))

        well_interference_score = float(candidate.predicted_12mo_oil * total_penalty_factor)
        total_interference_score += well_interference_score

        adjusted_curve = candidate.base_curve * (1.0 - total_penalty_factor)
        adjusted_new_curves.append(adjusted_curve)

        local_spacing_penalty = float(spacing_per_well.get(candidate.candidate_id, 0.0))
        local_density_penalty = float(density_per_well.get(candidate.candidate_id, 0.0))
        final_contribution = (
            float(candidate.predicted_12mo_oil)
            - settings.interference_penalty_weight * well_interference_score
            - settings.spacing_penalty_weight * local_spacing_penalty
            - settings.density_penalty_weight * local_density_penalty
        )

        per_well_rows.append(
            {
                "candidate_id": candidate.candidate_id,
                "latitude": float(candidate.latitude),
                "longitude": float(candidate.longitude),
                "predicted_12mo_oil": float(candidate.predicted_12mo_oil),
                "interference_score": well_interference_score,
                "spacing_penalty": local_spacing_penalty,
                "density_penalty": local_density_penalty,
                "final_score_contribution": float(final_contribution),
                "used_ml_model": bool(candidate.used_ml_model),
                "estimation_source": str(candidate.estimation_source),
            }
        )

        for impact in existing_impacts:
            lease_id = str(impact["lease_id"])
            if lease_id not in impacted_by_lease:
                impacted_by_lease[lease_id] = {
                    "lease_id": lease_id,
                    "lease_name": str(impact["lease_name"]),
                    "distance_m": float(impact["distance_m"]),
                    "penalty_sum": 0.0,
                    "well_ids": set(),
                }

            impacted_by_lease[lease_id]["penalty_sum"] += float(impact["penalty_factor"])
            impacted_by_lease[lease_id]["distance_m"] = min(
                float(impacted_by_lease[lease_id]["distance_m"]),
                float(impact["distance_m"]),
            )
            impacted_by_lease[lease_id]["well_ids"].add(candidate.candidate_id)

    adjusted_baseline_per_lease = {lease_id: values.copy() for lease_id, values in baseline_forecasts.items()}
    impacted_existing_leases: list[dict[str, Any]] = []

    for lease_id, impact in impacted_by_lease.items():
        penalty_factor = float(min(0.8, float(impact["penalty_sum"])))
        if lease_id in adjusted_baseline_per_lease:
            adjusted_baseline_per_lease[lease_id] = adjusted_baseline_per_lease[lease_id] * (1.0 - penalty_factor)

        impacted_existing_leases.append(
            {
                "lease_id": lease_id,
                "lease_name": str(impact["lease_name"]),
                "distance_m": float(impact["distance_m"]),
                "penalty_factor": penalty_factor,
                "impacting_new_well_count": int(len(impact["well_ids"])),
            }
        )

    impacted_existing_leases.sort(key=lambda row: row["penalty_factor"], reverse=True)

    adjusted_baseline_total = (
        np.sum(np.array(list(adjusted_baseline_per_lease.values())), axis=0)
        if adjusted_baseline_per_lease
        else np.zeros(len(months), dtype=float)
    )
    new_well_total = (
        np.sum(np.array(adjusted_new_curves), axis=0) if adjusted_new_curves else np.zeros(len(months), dtype=float)
    )
    scenario_total = adjusted_baseline_total + new_well_total

    layout_score = score_layout(
        total_predicted_12mo_oil=total_predicted_12mo_oil,
        total_interference_score=total_interference_score,
        spacing_penalty=spacing_penalty_total,
        overdevelopment_penalty=density_penalty_total,
        interference_weight=settings.interference_penalty_weight,
        spacing_weight=settings.spacing_penalty_weight,
        density_weight=settings.density_penalty_weight,
    )

    def _series(values: np.ndarray) -> list[dict[str, float | str]]:
        return [
            {
                "date": months[i].isoformat(),
                "oil_volume_bbl": float(values[i]),
            }
            for i in range(len(values))
        ]

    return {
        "wells": per_well_rows,
        "summary": {
            "layout_score": float(layout_score),
            "total_predicted_12mo_oil": float(total_predicted_12mo_oil),
            "total_interference_score": float(total_interference_score),
            "total_spacing_penalty": float(spacing_penalty_total),
            "total_density_penalty": float(density_penalty_total),
            "baseline_cumulative": float(baseline_total.sum()),
            "scenario_cumulative": float(scenario_total.sum()),
            "delta_cumulative": float(scenario_total.sum() - baseline_total.sum()),
            "impacted_leases_count": int(len(impacted_existing_leases)),
        },
        "scenario_total_forecast": _series(scenario_total),
        "baseline_total_forecast": _series(baseline_total),
        "impacted_existing_leases": impacted_existing_leases,
    }


def _run_greedy_layout(
    seed: CandidatePoint,
    candidates: list[CandidatePoint],
    num_new_wells: int,
    leases_df: pd.DataFrame,
    baseline_forecasts: dict[str, np.ndarray],
    baseline_total: np.ndarray,
    months: list,
    minimum_spacing_m: float,
    interference_radius_m: float,
    penalty_strength: float,
    settings: Settings,
) -> dict[str, Any] | None:
    selected: list[CandidatePoint] = [seed]
    remaining = [c for c in candidates if c.candidate_id != seed.candidate_id]

    while len(selected) < num_new_wells:
        best_candidate: CandidatePoint | None = None
        best_eval: dict[str, Any] | None = None

        for candidate in remaining:
            too_close = any(
                haversine_m(candidate.latitude, candidate.longitude, w.latitude, w.longitude) < minimum_spacing_m
                for w in selected
            )
            if too_close:
                continue

            trial_layout = selected + [candidate]
            eval_result = _evaluate_layout(
                layout_candidates=trial_layout,
                leases_df=leases_df,
                baseline_forecasts=baseline_forecasts,
                baseline_total=baseline_total,
                months=months,
                minimum_spacing_m=minimum_spacing_m,
                interference_radius_m=interference_radius_m,
                penalty_strength=penalty_strength,
                settings=settings,
            )
            if eval_result is None:
                continue

            if best_eval is None or eval_result["summary"]["layout_score"] > best_eval["summary"]["layout_score"]:
                best_candidate = candidate
                best_eval = eval_result

        if best_candidate is None:
            return None

        selected.append(best_candidate)
        remaining = [c for c in remaining if c.candidate_id != best_candidate.candidate_id]

    return _evaluate_layout(
        layout_candidates=selected,
        leases_df=leases_df,
        baseline_forecasts=baseline_forecasts,
        baseline_total=baseline_total,
        months=months,
        minimum_spacing_m=minimum_spacing_m,
        interference_radius_m=interference_radius_m,
        penalty_strength=penalty_strength,
        settings=settings,
    )


def _format_layout_wells(wells: list[dict[str, Any]]) -> list[dict[str, Any]]:
    out: list[dict[str, Any]] = []
    for idx, row in enumerate(wells, start=1):
        out.append(
            {
                "well_id": f"NEW_{idx}",
                "latitude": float(row["latitude"]),
                "longitude": float(row["longitude"]),
                "predicted_12mo_oil": float(row["predicted_12mo_oil"]),
                "interference_score": float(row["interference_score"]),
                "spacing_penalty": float(row["spacing_penalty"]),
                "density_penalty": float(row.get("density_penalty", 0.0)),
                "final_score_contribution": float(row["final_score_contribution"]),
                "used_ml_model": bool(row.get("used_ml_model", False)),
                "estimation_source": str(row.get("estimation_source", "unknown")),
            }
        )
    return out


def optimize_multi_well_layout(
    repo: DataRepository,
    model_manager: "ModelManager | None",
    settings: Settings,
    bbox: dict[str, float],
    num_new_wells: int,
    minimum_spacing_m: float,
    interference_radius_m: float,
    penalty_strength: float,
    months_forecast: int,
    candidate_pool_size: int,
    lateral_length_ft: float,
) -> dict[str, Any]:
    if num_new_wells < 1:
        raise ValueError("num_new_wells must be at least 1.")
    if minimum_spacing_m <= 0:
        raise ValueError("minimum_spacing_m must be greater than 0.")
    if candidate_pool_size < num_new_wells:
        raise ValueError("candidate_pool_size must be greater than or equal to num_new_wells.")

    leases = repo.get_leases()
    baseline_forecasts, baseline_total = build_baseline_forecasts(repo, months_forecast=months_forecast)

    first_forecast_month = next_month_start(repo.latest_production_date())
    months = month_starts(first_forecast_month, months_forecast)

    candidates = _sample_candidate_pool(
        repo=repo,
        model_manager=model_manager,
        bbox=bbox,
        candidate_pool_size=candidate_pool_size,
        minimum_spacing_m=minimum_spacing_m,
        months_forecast=months_forecast,
        lateral_length_ft=lateral_length_ft,
    )
    if len(candidates) < num_new_wells:
        raise ValueError("Not enough valid candidate points after filtering. Increase candidate_pool_size.")

    single_scores: list[tuple[float, CandidatePoint]] = []
    for candidate in candidates:
        eval_single = _evaluate_layout(
            layout_candidates=[candidate],
            leases_df=leases,
            baseline_forecasts=baseline_forecasts,
            baseline_total=baseline_total,
            months=months,
            minimum_spacing_m=minimum_spacing_m,
            interference_radius_m=interference_radius_m,
            penalty_strength=penalty_strength,
            settings=settings,
        )
        if eval_single is None:
            continue
        single_scores.append((float(eval_single["summary"]["layout_score"]), candidate))

    if not single_scores:
        raise ValueError("No valid seed points found for layout optimization.")

    single_scores.sort(key=lambda pair: pair[0], reverse=True)
    seed_count = min(max(3, num_new_wells), len(single_scores), 6)
    seed_candidates = [candidate for _, candidate in single_scores[:seed_count]]

    evaluated_layouts: list[dict[str, Any]] = []
    for seed in seed_candidates:
        layout_eval = _run_greedy_layout(
            seed=seed,
            candidates=candidates,
            num_new_wells=num_new_wells,
            leases_df=leases,
            baseline_forecasts=baseline_forecasts,
            baseline_total=baseline_total,
            months=months,
            minimum_spacing_m=minimum_spacing_m,
            interference_radius_m=interference_radius_m,
            penalty_strength=penalty_strength,
            settings=settings,
        )
        if layout_eval is not None:
            evaluated_layouts.append(layout_eval)

    if not evaluated_layouts:
        raise ValueError("Could not build a feasible multi-well layout with the current constraints.")

    evaluated_layouts.sort(key=lambda item: item["summary"]["layout_score"], reverse=True)
    best = evaluated_layouts[0]
    top_layouts_raw = evaluated_layouts[:MAX_TOP_LAYOUTS]

    best_layout = _format_layout_wells(best["wells"])
    top_layouts = [
        {
            "layout_rank": idx + 1,
            "layout_score": float(layout["summary"]["layout_score"]),
            "wells": _format_layout_wells(layout["wells"]),
        }
        for idx, layout in enumerate(top_layouts_raw)
    ]

    notes = (
        "Layout score is optimized under current assumptions: ML/analog productivity estimate, "
        "distance-based interference, minimum spacing, and a simple overdevelopment penalty. "
        "This is not a true subsurface-optimal field plan."
    )

    return {
        "best_layout": best_layout,
        "summary": best["summary"],
        "scenario_total_forecast": best["scenario_total_forecast"],
        "baseline_total_forecast": best["baseline_total_forecast"],
        "impacted_existing_leases": best["impacted_existing_leases"],
        "top_layouts": top_layouts,
        "score_weights": {
            "interference_weight": float(settings.interference_penalty_weight),
            "spacing_weight": float(settings.spacing_penalty_weight),
            "density_weight": float(settings.density_penalty_weight),
        },
        "scoring_notes": notes,
    }
