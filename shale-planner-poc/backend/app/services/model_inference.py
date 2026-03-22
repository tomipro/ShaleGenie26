from __future__ import annotations

from dataclasses import dataclass
from typing import Any

import joblib
import numpy as np
import pandas as pd

from app.core.config import Settings
from app.services.data_loader import DataRepository
from app.services.features import (
    build_point_features_from_training,
    build_training_dataset,
)
from app.services.model_training import TrainResult, load_metrics, train_model_from_dataset
from app.utils.logging import get_logger

logger = get_logger(__name__)


@dataclass
class PointPrediction:
    predicted_12mo_oil: float
    features_used: dict[str, Any]
    nearest_lease_id: str | None
    model_info: dict[str, Any]


class ModelManager:
    def __init__(self, settings: Settings, repo: DataRepository):
        self.settings = settings
        self.repo = repo
        self.model_payload: dict[str, Any] | None = None
        self.metrics_payload: dict[str, Any] | None = None
        self.training_dataset_cache: pd.DataFrame | None = None

    def initialize(self) -> None:
        self.refresh_feature_cache()
        self.load_model_if_exists()
        self.metrics_payload = load_metrics(self.settings.ml_metrics_path)

    @property
    def has_model(self) -> bool:
        return self.model_payload is not None and "pipeline" in self.model_payload

    def load_model_if_exists(self) -> None:
        path = self.settings.model_artifact_path
        if not path.exists():
            self.model_payload = None
            return

        try:
            payload = joblib.load(path)
            if not isinstance(payload, dict) or "pipeline" not in payload:
                logger.warning("ML artifact exists but has invalid structure: %s", path)
                self.model_payload = None
                return

            self.model_payload = payload
            logger.info("Loaded ML model artifact from %s", path)
        except Exception as exc:  # noqa: BLE001
            logger.exception("Failed loading ML model artifact: %s", exc)
            self.model_payload = None

    def status(self) -> dict[str, Any]:
        metrics_rows = None
        if self.metrics_payload is not None:
            metrics_rows = self.metrics_payload.get("training_rows")

        training_rows = self.model_payload.get("training_rows") if self.model_payload else metrics_rows

        return {
            "model_exists": self.has_model,
            "model_type": self.model_payload.get("model_type") if self.model_payload else None,
            "trained_at": self.model_payload.get("trained_at") if self.model_payload else None,
            "training_rows": training_rows,
        }

    def train(self) -> TrainResult:
        training_df = self.refresh_feature_cache()
        result = train_model_from_dataset(
            training_df=training_df,
            artifact_path=self.settings.model_artifact_path,
            metrics_path=self.settings.ml_metrics_path,
        )
        self.load_model_if_exists()
        self.metrics_payload = result.metrics
        return result

    def refresh_feature_cache(self) -> pd.DataFrame:
        self.training_dataset_cache = build_training_dataset(self.repo)
        return self.training_dataset_cache

    def latest_metrics(self) -> dict[str, Any] | None:
        if self.metrics_payload is not None:
            return self.metrics_payload

        self.metrics_payload = load_metrics(self.settings.ml_metrics_path)
        return self.metrics_payload

    def predict_point(self, latitude: float, longitude: float) -> PointPrediction:
        if not self.has_model:
            raise RuntimeError("ML model is not trained or not loaded.")

        assert self.model_payload is not None
        pipeline = self.model_payload["pipeline"]
        feature_columns: list[str] = list(self.model_payload.get("feature_columns", []))

        if self.training_dataset_cache is None:
            self.refresh_feature_cache()
        assert self.training_dataset_cache is not None

        point = build_point_features_from_training(
            self.training_dataset_cache,
            latitude=latitude,
            longitude=longitude,
        )
        features = point.features.copy()

        row: dict[str, Any] = {}
        for col in feature_columns:
            value = features.get(col)
            if value is None:
                # Keep numeric/categorical missing explicit for the preprocessing imputers.
                row[col] = np.nan
            else:
                row[col] = value

        x = pd.DataFrame([row])
        predicted = float(pipeline.predict(x)[0])

        return PointPrediction(
            predicted_12mo_oil=max(predicted, 0.0),
            features_used=features,
            nearest_lease_id=point.nearest_lease_id,
            model_info={
                "model_type": self.model_payload.get("model_type"),
                "trained_at": self.model_payload.get("trained_at"),
                "training_rows": self.model_payload.get("training_rows"),
                "feature_importances": self.model_payload.get("feature_importances", []),
            },
        )
