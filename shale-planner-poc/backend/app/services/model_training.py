from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime, timezone
from pathlib import Path
from typing import Any
import json

import joblib
import numpy as np
import pandas as pd
from sklearn.compose import ColumnTransformer
from sklearn.ensemble import RandomForestRegressor
from sklearn.impute import SimpleImputer
from sklearn.metrics import mean_absolute_error, mean_squared_error, r2_score
from sklearn.model_selection import train_test_split
from sklearn.pipeline import Pipeline
from sklearn.preprocessing import OneHotEncoder

from app.services.features import (
    CATEGORICAL_FEATURE_COLUMNS,
    NUMERIC_FEATURE_COLUMNS,
    TARGET_COLUMN,
)


@dataclass
class TrainResult:
    metrics: dict[str, Any]
    model_type: str
    trained_at: str
    training_rows: int
    feature_importances: list[dict[str, float | str]]
    artifact_path: Path


def _metric_block(y_true: np.ndarray, y_pred: np.ndarray) -> dict[str, float | None]:
    if len(y_true) == 0:
        return {"mae": None, "rmse": None, "r2": None}

    mae = float(mean_absolute_error(y_true, y_pred))
    rmse = float(np.sqrt(mean_squared_error(y_true, y_pred)))

    if len(y_true) < 2:
        r2 = None
    else:
        try:
            r2_value = float(r2_score(y_true, y_pred))
            r2 = r2_value
        except Exception:  # noqa: BLE001
            r2 = None

    return {"mae": mae, "rmse": rmse, "r2": r2}


def _build_preprocessor(feature_df: pd.DataFrame) -> tuple[ColumnTransformer, list[str], list[str]]:
    numeric_features = [col for col in NUMERIC_FEATURE_COLUMNS if col in feature_df.columns]
    categorical_features = [col for col in CATEGORICAL_FEATURE_COLUMNS if col in feature_df.columns]

    numeric_pipeline = Pipeline(
        steps=[
            ("imputer", SimpleImputer(strategy="median")),
        ]
    )
    categorical_pipeline = Pipeline(
        steps=[
            ("imputer", SimpleImputer(strategy="most_frequent")),
            ("encoder", OneHotEncoder(handle_unknown="ignore")),
        ]
    )

    preprocessor = ColumnTransformer(
        transformers=[
            ("num", numeric_pipeline, numeric_features),
            ("cat", categorical_pipeline, categorical_features),
        ],
        remainder="drop",
    )
    return preprocessor, numeric_features, categorical_features


def _feature_importances_from_pipeline(trained_pipeline: Pipeline, top_n: int = 10) -> list[dict[str, float | str]]:
    try:
        preprocessor: ColumnTransformer = trained_pipeline.named_steps["preprocess"]
        model: RandomForestRegressor = trained_pipeline.named_steps["model"]

        transformed_names = preprocessor.get_feature_names_out()
        importances = model.feature_importances_

        pairs = [
            {"feature": str(feature_name), "importance": float(score)}
            for feature_name, score in zip(transformed_names, importances, strict=False)
        ]
        pairs.sort(key=lambda item: item["importance"], reverse=True)
        return pairs[:top_n]
    except Exception:  # noqa: BLE001
        return []


def _fit_pipeline(
    x_train: pd.DataFrame,
    y_train: np.ndarray,
    random_state: int = 26,
) -> tuple[Pipeline, list[str], list[str]]:
    preprocessor, numeric_features, categorical_features = _build_preprocessor(x_train)

    model = RandomForestRegressor(
        n_estimators=400,
        random_state=random_state,
        min_samples_leaf=2,
        n_jobs=1,
    )

    pipeline = Pipeline(
        steps=[
            ("preprocess", preprocessor),
            ("model", model),
        ]
    )
    pipeline.fit(x_train, y_train)
    return pipeline, numeric_features, categorical_features


def train_model_from_dataset(training_df: pd.DataFrame, artifact_path: Path, metrics_path: Path) -> TrainResult:
    if training_df.empty:
        raise ValueError("Training dataset is empty. Load production/lease data first.")

    if TARGET_COLUMN not in training_df.columns:
        raise ValueError(f"Missing target column: {TARGET_COLUMN}")

    work = training_df.copy()

    feature_columns = [
        col
        for col in work.columns
        if col
        not in {
            "lease_id",
            "first_production_date",
            TARGET_COLUMN,
        }
    ]

    x_all = work[feature_columns].copy()
    y_all = work[TARGET_COLUMN].astype(float).to_numpy()

    if len(x_all) < 10:
        raise ValueError("Need at least 10 leases to train a stable model.")

    # Random holdout split by lease rows.
    x_train, x_test, y_train, y_test = train_test_split(
        x_all,
        y_all,
        test_size=0.25,
        random_state=26,
    )

    random_pipeline, numeric_features, categorical_features = _fit_pipeline(x_train, y_train, random_state=26)
    random_pred = random_pipeline.predict(x_test)
    random_metrics = _metric_block(y_test, random_pred)

    # Time-aware split: train on earlier first-production leases, test on later leases.
    if "first_production_date" in work.columns:
        dated = work.copy()
        dated.loc[:, "first_production_date"] = pd.to_datetime(dated["first_production_date"], errors="coerce")
        dated = dated.dropna(subset=["first_production_date"]).sort_values("first_production_date")

        if len(dated) >= 10:
            split_index = max(1, int(len(dated) * 0.7))
            train_t = dated.iloc[:split_index]
            test_t = dated.iloc[split_index:]

            x_train_t = train_t[feature_columns]
            y_train_t = train_t[TARGET_COLUMN].astype(float).to_numpy()
            x_test_t = test_t[feature_columns]
            y_test_t = test_t[TARGET_COLUMN].astype(float).to_numpy()

            if len(test_t) > 0 and len(train_t) > 1:
                time_pipeline, _, _ = _fit_pipeline(x_train_t, y_train_t, random_state=27)
                time_pred = time_pipeline.predict(x_test_t)
                time_metrics = _metric_block(y_test_t, time_pred)
            else:
                time_metrics = {"mae": None, "rmse": None, "r2": None}
        else:
            time_metrics = {"mae": None, "rmse": None, "r2": None}
    else:
        time_metrics = {"mae": None, "rmse": None, "r2": None}

    # Fit final model on all available rows.
    final_pipeline, _, _ = _fit_pipeline(x_all, y_all, random_state=42)

    trained_at = datetime.now(timezone.utc).isoformat()
    feature_importances = _feature_importances_from_pipeline(final_pipeline, top_n=10)

    artifact_payload = {
        "pipeline": final_pipeline,
        "model_type": "RandomForestRegressor",
        "feature_columns": feature_columns,
        "numeric_features": numeric_features,
        "categorical_features": categorical_features,
        "trained_at": trained_at,
        "training_rows": int(len(work)),
        "feature_importances": feature_importances,
    }

    artifact_path.parent.mkdir(parents=True, exist_ok=True)
    joblib.dump(artifact_payload, artifact_path)

    metrics_payload = {
        "model_type": artifact_payload["model_type"],
        "trained_at": trained_at,
        "training_rows": int(len(work)),
        "target_name": TARGET_COLUMN,
        "random_split": random_metrics,
        "time_split": time_metrics,
        "feature_importances": feature_importances,
        "notes": (
            "This model estimates 12-month cumulative oil from historical lease context and spatial analogs. "
            "It does not represent subsurface physics or guarantee drilling outcomes."
        ),
    }

    metrics_path.parent.mkdir(parents=True, exist_ok=True)
    metrics_path.write_text(json.dumps(metrics_payload, indent=2), encoding="utf-8")

    return TrainResult(
        metrics=metrics_payload,
        model_type=artifact_payload["model_type"],
        trained_at=trained_at,
        training_rows=int(len(work)),
        feature_importances=feature_importances,
        artifact_path=artifact_path,
    )


def load_metrics(metrics_path: Path) -> dict[str, Any] | None:
    if not metrics_path.exists():
        return None

    try:
        content = metrics_path.read_text(encoding="utf-8")
        parsed = json.loads(content)
        if isinstance(parsed, dict):
            return parsed
        return None
    except Exception:  # noqa: BLE001
        return None
