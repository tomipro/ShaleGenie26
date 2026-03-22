from __future__ import annotations

import pandas as pd

from app.utils.geo import haversine_m


def penalty_from_distance(distance_m: float, radius_m: float, penalty_strength: float) -> float:
    """
    Distance-based interference penalty.

    if distance > radius: penalty = 0
    else: penalty = penalty_strength * (1 - distance/radius)
    """
    if radius_m <= 0 or distance_m > radius_m:
        return 0.0
    base = float(penalty_strength) * (1.0 - float(distance_m) / float(radius_m))
    return float(max(base, 0.0))


def compute_impacts(
    leases_df: pd.DataFrame,
    latitude: float,
    longitude: float,
    radius_m: float,
    penalty_strength: float,
) -> list[dict[str, float | str]]:
    impacts: list[dict[str, float | str]] = []

    for _, row in leases_df.iterrows():
        distance = haversine_m(latitude, longitude, float(row["latitude"]), float(row["longitude"]))
        penalty = penalty_from_distance(distance, radius_m, penalty_strength)
        if penalty <= 0:
            continue

        impacts.append(
            {
                "lease_id": str(row["lease_id"]),
                "lease_name": str(row["lease_name"]),
                "distance_m": float(distance),
                "penalty_factor": float(penalty),
            }
        )

    impacts.sort(key=lambda item: item["penalty_factor"], reverse=True)
    return impacts
