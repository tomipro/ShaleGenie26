from __future__ import annotations

from dataclasses import dataclass

import numpy as np
import pandas as pd

from app.services.data_loader import DataRepository
from app.utils.geo import haversine_m

TARGET_COLUMN = "target_12mo_oil_bbl"

NUMERIC_FEATURE_COLUMNS = [
    "latitude",
    "longitude",
    "nearby_lease_count_1km",
    "nearby_lease_count_3km",
    "nearby_avg_12mo_oil_1km",
    "nearby_avg_12mo_oil_3km",
    "nearby_max_12mo_oil_3km",
    "nearest_lease_distance_m",
    "local_density_score",
    "county_avg_12mo_oil",
    "field_avg_12mo_oil",
]

CATEGORICAL_FEATURE_COLUMNS = ["operator", "county", "field_name"]


@dataclass
class PointFeatureResult:
    features: dict[str, float | str | None]
    nearest_lease_id: str | None


def build_target_table(production_df: pd.DataFrame) -> pd.DataFrame:
    rows: list[dict[str, object]] = []

    for lease_id, group in production_df.groupby("lease_id"):
        ordered = group.sort_values("date")
        first_date = ordered["date"].min()
        first12 = ordered.head(12)

        rows.append(
            {
                "lease_id": str(lease_id),
                "first_production_date": pd.Timestamp(first_date).date().isoformat(),
                "months_observed": int(len(ordered)),
                TARGET_COLUMN: float(first12["oil_volume_bbl"].sum()),
            }
        )

    return pd.DataFrame(rows)


def _safe_stat(values: np.ndarray, fn: str) -> float:
    if len(values) == 0:
        return float("nan")
    if fn == "mean":
        return float(np.nanmean(values))
    if fn == "max":
        return float(np.nanmax(values))
    raise ValueError(f"Unsupported stat: {fn}")


def _spatial_context(
    latitude: float,
    longitude: float,
    reference: pd.DataFrame,
    exclude_lease_id: str | None = None,
) -> tuple[dict[str, float], str | None]:
    if reference.empty:
        return (
            {
                "nearby_lease_count_1km": 0.0,
                "nearby_lease_count_3km": 0.0,
                "nearby_avg_12mo_oil_1km": float("nan"),
                "nearby_avg_12mo_oil_3km": float("nan"),
                "nearby_max_12mo_oil_3km": float("nan"),
                "nearest_lease_distance_m": float("nan"),
                "local_density_score": 0.0,
            },
            None,
        )

    ref = reference.copy()
    if exclude_lease_id is not None:
        ref = ref.loc[ref["lease_id"] != exclude_lease_id].copy()

    if ref.empty:
        return (
            {
                "nearby_lease_count_1km": 0.0,
                "nearby_lease_count_3km": 0.0,
                "nearby_avg_12mo_oil_1km": float("nan"),
                "nearby_avg_12mo_oil_3km": float("nan"),
                "nearby_max_12mo_oil_3km": float("nan"),
                "nearest_lease_distance_m": float("nan"),
                "local_density_score": 0.0,
            },
            None,
        )

    ref.loc[:, "distance_m"] = ref.apply(
        lambda row: haversine_m(latitude, longitude, float(row["latitude"]), float(row["longitude"])),
        axis=1,
    )

    within_1km = ref.loc[ref["distance_m"] <= 1_000]
    within_3km = ref.loc[ref["distance_m"] <= 3_000]

    nearest_row = ref.sort_values("distance_m").iloc[0]
    nearest_lease_id = str(nearest_row["lease_id"])

    # Density emphasizes close neighbors while tapering far ones.
    density_score = float(np.sum(1.0 / (1.0 + ref["distance_m"].to_numpy() / 1_000.0)))

    features = {
        "nearby_lease_count_1km": float(len(within_1km)),
        "nearby_lease_count_3km": float(len(within_3km)),
        "nearby_avg_12mo_oil_1km": _safe_stat(within_1km[TARGET_COLUMN].to_numpy(dtype=float), "mean"),
        "nearby_avg_12mo_oil_3km": _safe_stat(within_3km[TARGET_COLUMN].to_numpy(dtype=float), "mean"),
        "nearby_max_12mo_oil_3km": _safe_stat(within_3km[TARGET_COLUMN].to_numpy(dtype=float), "max"),
        "nearest_lease_distance_m": float(nearest_row["distance_m"]),
        "local_density_score": density_score,
    }

    return features, nearest_lease_id


def build_training_dataset(repo: DataRepository) -> pd.DataFrame:
    leases = repo.get_leases().copy()
    production = repo.get_all_production().copy()

    targets = build_target_table(production)

    base = leases.merge(targets, on="lease_id", how="inner")
    if base.empty:
        return pd.DataFrame()

    base = base.loc[base["months_observed"] >= 6].copy()
    if base.empty:
        return pd.DataFrame()

    reference_cols = ["lease_id", "latitude", "longitude", TARGET_COLUMN, "county", "field_name", "operator"]
    reference = base[reference_cols].copy()

    county_mean_map = base.groupby("county", dropna=False)[TARGET_COLUMN].mean().to_dict()
    field_mean_map = base.groupby("field_name", dropna=False)[TARGET_COLUMN].mean().to_dict()

    rows: list[dict[str, object]] = []
    for _, row in base.iterrows():
        lease_id = str(row["lease_id"])
        lat = float(row["latitude"])
        lon = float(row["longitude"])

        spatial, _ = _spatial_context(lat, lon, reference, exclude_lease_id=lease_id)

        county = None if pd.isna(row.get("county")) else str(row.get("county"))
        field_name = None if pd.isna(row.get("field_name")) else str(row.get("field_name"))
        operator = None if pd.isna(row.get("operator")) else str(row.get("operator"))

        rows.append(
            {
                "lease_id": lease_id,
                "first_production_date": str(row["first_production_date"]),
                TARGET_COLUMN: float(row[TARGET_COLUMN]),
                "latitude": lat,
                "longitude": lon,
                "operator": operator,
                "county": county,
                "field_name": field_name,
                **spatial,
                "county_avg_12mo_oil": county_mean_map.get(county, float("nan")),
                "field_avg_12mo_oil": field_mean_map.get(field_name, float("nan")),
            }
        )

    return pd.DataFrame(rows)


def build_point_features_from_training(
    training: pd.DataFrame,
    latitude: float,
    longitude: float,
) -> PointFeatureResult:
    if training.empty:
        return PointFeatureResult(
            features={
                "latitude": float(latitude),
                "longitude": float(longitude),
                "operator": None,
                "county": None,
                "field_name": None,
                "nearby_lease_count_1km": 0.0,
                "nearby_lease_count_3km": 0.0,
                "nearby_avg_12mo_oil_1km": float("nan"),
                "nearby_avg_12mo_oil_3km": float("nan"),
                "nearby_max_12mo_oil_3km": float("nan"),
                "nearest_lease_distance_m": float("nan"),
                "local_density_score": 0.0,
                "county_avg_12mo_oil": float("nan"),
                "field_avg_12mo_oil": float("nan"),
            },
            nearest_lease_id=None,
        )

    reference_cols = ["lease_id", "latitude", "longitude", TARGET_COLUMN, "county", "field_name", "operator"]
    reference = training[reference_cols].copy()

    spatial, nearest_lease_id = _spatial_context(float(latitude), float(longitude), reference)

    nearest_row = None
    if nearest_lease_id is not None:
        nearest_row = reference.loc[reference["lease_id"] == nearest_lease_id].head(1)

    county = None
    field_name = None
    operator = None
    if nearest_row is not None and not nearest_row.empty:
        n = nearest_row.iloc[0]
        county = None if pd.isna(n.get("county")) else str(n.get("county"))
        field_name = None if pd.isna(n.get("field_name")) else str(n.get("field_name"))
        operator = None if pd.isna(n.get("operator")) else str(n.get("operator"))

    county_mean_map = training.groupby("county", dropna=False)[TARGET_COLUMN].mean().to_dict()
    field_mean_map = training.groupby("field_name", dropna=False)[TARGET_COLUMN].mean().to_dict()

    features: dict[str, float | str | None] = {
        "latitude": float(latitude),
        "longitude": float(longitude),
        "operator": operator,
        "county": county,
        "field_name": field_name,
        **spatial,
        "county_avg_12mo_oil": county_mean_map.get(county, float("nan")),
        "field_avg_12mo_oil": field_mean_map.get(field_name, float("nan")),
    }

    return PointFeatureResult(features=features, nearest_lease_id=nearest_lease_id)


def build_point_features(repo: DataRepository, latitude: float, longitude: float) -> PointFeatureResult:
    training = build_training_dataset(repo)
    return build_point_features_from_training(training, latitude=latitude, longitude=longitude)
