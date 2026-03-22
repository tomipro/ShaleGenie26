from __future__ import annotations

from collections import defaultdict

import pandas as pd

from app.services.interference import penalty_from_distance
from app.utils.geo import haversine_m


def compute_spacing_penalties(
    wells: list[dict],
    minimum_spacing_m: float,
) -> tuple[float, dict[str, float], bool]:
    """
    Compute layout spacing penalties.

    Hard rule:
    - if any pair is closer than minimum_spacing_m, layout is invalid.

    Soft rule:
    - add a tapering penalty when spacing is between minimum_spacing_m and 1.5 * minimum_spacing_m.
    """
    total_spacing_penalty = 0.0
    per_well_penalty: dict[str, float] = defaultdict(float)
    violated_minimum_spacing = False

    if len(wells) < 2:
        return total_spacing_penalty, dict(per_well_penalty), violated_minimum_spacing

    soft_spacing_m = max(minimum_spacing_m * 1.5, minimum_spacing_m + 200.0)

    for i in range(len(wells)):
        for j in range(i + 1, len(wells)):
            w1 = wells[i]
            w2 = wells[j]
            distance_m = haversine_m(w1["latitude"], w1["longitude"], w2["latitude"], w2["longitude"])

            if distance_m < minimum_spacing_m:
                violated_minimum_spacing = True

            if distance_m >= soft_spacing_m:
                continue

            avg_pred = 0.5 * (float(w1["predicted_12mo_oil"]) + float(w2["predicted_12mo_oil"]))
            penalty = avg_pred * max(0.0, (soft_spacing_m - distance_m) / soft_spacing_m)
            total_spacing_penalty += penalty
            per_well_penalty[str(w1["candidate_id"])] += penalty * 0.5
            per_well_penalty[str(w2["candidate_id"])] += penalty * 0.5

    return float(total_spacing_penalty), dict(per_well_penalty), violated_minimum_spacing


def compute_overdevelopment_penalties(
    wells: list[dict],
    leases_df: pd.DataFrame,
    radius_m: float,
) -> tuple[float, dict[str, float]]:
    """
    Penalize layouts that pack too many new wells into already dense developed areas.

    For each new well:
    - count existing leases inside the interference radius
    - apply penalty only above a reference local count
    """
    total_penalty = 0.0
    per_well_penalty: dict[str, float] = defaultdict(float)
    dense_ref_count = 5.0

    for well in wells:
        local_count = 0
        for _, lease in leases_df.iterrows():
            distance_m = haversine_m(
                float(well["latitude"]),
                float(well["longitude"]),
                float(lease["latitude"]),
                float(lease["longitude"]),
            )
            if distance_m <= radius_m:
                local_count += 1

        local_ratio = max(0.0, (float(local_count) - dense_ref_count) / dense_ref_count)
        penalty = float(well["predicted_12mo_oil"]) * local_ratio
        total_penalty += penalty
        per_well_penalty[str(well["candidate_id"])] = penalty

    return float(total_penalty), dict(per_well_penalty)


def compute_new_well_pair_penalties(
    wells: list[dict],
    radius_m: float,
    penalty_strength: float,
) -> dict[str, float]:
    """Pairwise interference among new wells using the same distance-based penalty formula."""
    per_well_penalty: dict[str, float] = defaultdict(float)

    if len(wells) < 2:
        return dict(per_well_penalty)

    for i in range(len(wells)):
        for j in range(i + 1, len(wells)):
            w1 = wells[i]
            w2 = wells[j]
            distance_m = haversine_m(w1["latitude"], w1["longitude"], w2["latitude"], w2["longitude"])
            pair_penalty = penalty_from_distance(distance_m, radius_m, penalty_strength)
            if pair_penalty <= 0:
                continue

            per_well_penalty[str(w1["candidate_id"])] += pair_penalty
            per_well_penalty[str(w2["candidate_id"])] += pair_penalty

    return dict(per_well_penalty)


def score_layout(
    total_predicted_12mo_oil: float,
    total_interference_score: float,
    spacing_penalty: float,
    overdevelopment_penalty: float,
    interference_weight: float,
    spacing_weight: float,
    density_weight: float,
) -> float:
    """
    Transparent layout-level score.

    layout_score =
        total_predicted_12mo_oil
        - interference_weight * total_interference_score
        - spacing_weight * spacing_penalty
        - density_weight * overdevelopment_penalty
    """
    return (
        float(total_predicted_12mo_oil)
        - float(interference_weight) * float(total_interference_score)
        - float(spacing_weight) * float(spacing_penalty)
        - float(density_weight) * float(overdevelopment_penalty)
    )
