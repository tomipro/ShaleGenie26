from __future__ import annotations

import os
from dataclasses import dataclass
from pathlib import Path


@dataclass(frozen=True)
class Settings:
    app_name: str = "ShaleGenie26 API"
    api_prefix: str = ""
    cors_origins: tuple[str, ...] = ("http://localhost:5173", "http://127.0.0.1:5173")

    data_raw_dir: Path = Path(__file__).resolve().parents[2] / "data" / "raw"
    data_processed_dir: Path = Path(__file__).resolve().parents[2] / "data" / "processed"

    leases_filename: str = "leases_mock.csv"
    production_filename: str = "production_mock.csv"

    model_artifact_filename: str = "ml_model.joblib"
    metrics_filename: str = "ml_metrics.json"

    # Optimization score weights
    interference_penalty_weight: float = 0.5
    spacing_penalty_weight: float = 0.25
    density_penalty_weight: float = 0.15

    @property
    def leases_path(self) -> Path:
        return self.data_raw_dir / self.leases_filename

    @property
    def production_path(self) -> Path:
        return self.data_raw_dir / self.production_filename

    @property
    def model_artifact_path(self) -> Path:
        return self.data_processed_dir / self.model_artifact_filename

    @property
    def ml_metrics_path(self) -> Path:
        return self.data_processed_dir / self.metrics_filename


def get_settings() -> Settings:
    raw_dir = os.getenv("DATA_RAW_DIR")
    processed_dir = os.getenv("DATA_PROCESSED_DIR")

    leases_file = os.getenv("LEASES_CSV", "leases_mock.csv")
    production_file = os.getenv("PRODUCTION_CSV", "production_mock.csv")

    model_artifact_filename = os.getenv("MODEL_ARTIFACT_FILENAME", "ml_model.joblib")
    metrics_filename = os.getenv("ML_METRICS_FILENAME", "ml_metrics.json")

    default_settings = Settings()
    data_raw_dir = Path(raw_dir).expanduser().resolve() if raw_dir else default_settings.data_raw_dir
    data_processed_dir = (
        Path(processed_dir).expanduser().resolve() if processed_dir else default_settings.data_processed_dir
    )

    cors = os.getenv("CORS_ORIGINS")
    cors_origins = tuple(part.strip() for part in cors.split(",")) if cors else default_settings.cors_origins

    interference_penalty_weight = float(os.getenv("INTERFERENCE_PENALTY_WEIGHT", "0.5"))
    spacing_penalty_weight = float(os.getenv("SPACING_PENALTY_WEIGHT", "0.25"))
    density_penalty_weight = float(os.getenv("DENSITY_PENALTY_WEIGHT", "0.15"))

    data_processed_dir.mkdir(parents=True, exist_ok=True)

    return Settings(
        cors_origins=cors_origins,
        data_raw_dir=data_raw_dir,
        data_processed_dir=data_processed_dir,
        leases_filename=leases_file,
        production_filename=production_file,
        model_artifact_filename=model_artifact_filename,
        metrics_filename=metrics_filename,
        interference_penalty_weight=interference_penalty_weight,
        spacing_penalty_weight=spacing_penalty_weight,
        density_penalty_weight=density_penalty_weight,
    )
