from __future__ import annotations

from typing import Any

from pydantic import BaseModel, Field


class HealthResponse(BaseModel):
    status: str
    data_loaded: bool
    message: str


class LeaseSummary(BaseModel):
    lease_id: str
    lease_name: str
    operator: str | None = None
    county: str | None = None
    field_name: str | None = None
    latitude: float
    longitude: float
    total_oil_observed_bbl: float = 0.0


class LeasesOverview(BaseModel):
    lease_count: int
    total_oil_observed_bbl: float


class LeasesResponse(BaseModel):
    leases: list[LeaseSummary]
    summary: LeasesOverview


class ProductionPoint(BaseModel):
    date: str
    oil_volume_bbl: float
    gas_volume_mcf: float


class FitPoint(BaseModel):
    date: str
    observed_oil_bbl: float
    fitted_oil_bbl: float


class ForecastPoint(BaseModel):
    date: str
    oil_volume_bbl: float


class DeclineFitSummary(BaseModel):
    method: str
    fallback_used: bool
    qi: float
    decline_rate_monthly: float
    observed_cumulative_bbl: float
    forecast_cumulative_bbl: float
    eur_bbl: float


class LeaseDetailsResponse(BaseModel):
    lease: LeaseSummary
    monthly_production: list[ProductionPoint]
    observed_vs_fit: list[FitPoint]
    forecast: list[ForecastPoint]
    decline_summary: DeclineFitSummary


class NewWellInput(BaseModel):
    latitude: float
    longitude: float
    lateral_length_ft: float = Field(default=7500, gt=0)
    bearing_deg: float = Field(default=90, ge=0, le=360)


class ScenarioRequest(BaseModel):
    new_well: NewWellInput
    interference_radius_m: float = Field(default=3000, gt=0)
    penalty_strength: float = Field(default=0.2, ge=0, le=1)
    months_forecast: int = Field(default=24, ge=1, le=120)


class ImpactedLease(BaseModel):
    lease_id: str
    lease_name: str
    distance_m: float
    penalty_factor: float


class NewWellPredictionSummary(BaseModel):
    predicted_12mo_oil: float
    source: str
    used_ml_model: bool
    features_used: dict[str, Any] | None = None


class ScenarioSummary(BaseModel):
    cumulative_new_well_bbl: float
    cumulative_baseline_bbl: float
    cumulative_scenario_bbl: float
    cumulative_delta_bbl: float
    impacted_lease_count: int
    comparables_used: int
    comparables_source: str
    predicted_12mo_oil: float
    interference_score: float
    decline_rate_monthly_assumed: float


class ScenarioResponse(BaseModel):
    new_well_forecast: list[ForecastPoint]
    baseline_total_forecast: list[ForecastPoint]
    scenario_total_forecast: list[ForecastPoint]
    impacted_leases: list[ImpactedLease]
    new_well_prediction: NewWellPredictionSummary
    summary: ScenarioSummary


class BoundingBox(BaseModel):
    min_lat: float
    min_lon: float
    max_lat: float
    max_lon: float


class OptimizationRequest(BaseModel):
    bbox: BoundingBox
    interference_radius_m: float = Field(default=3000, gt=0)
    penalty_strength: float = Field(default=0.2, ge=0, le=1)
    months_forecast: int = Field(default=24, ge=1, le=120)
    num_candidates: int = Field(default=80, ge=5, le=2000)


class CandidatePoint(BaseModel):
    latitude: float
    longitude: float
    score: float
    final_score: float
    predicted_12mo_oil: float
    interference_score: float
    spacing_penalty: float
    nearest_distance_m: float
    estimated_cumulative_bbl: float
    effective_cumulative_bbl: float
    total_penalty_factor: float
    comparables_used: int
    estimation_source: str
    used_ml_model: bool


class OptimizationResponse(BaseModel):
    best_point: CandidatePoint
    top_candidates: list[CandidatePoint]
    scoring_notes: str
    score_weights: dict[str, float]


class LayoutOptimizationRequest(BaseModel):
    bbox: BoundingBox
    num_new_wells: int = Field(default=3, ge=1, le=20)
    minimum_spacing_m: float = Field(default=1200, gt=0)
    interference_radius_m: float = Field(default=3000, gt=0)
    penalty_strength: float = Field(default=0.2, ge=0, le=1)
    months_forecast: int = Field(default=24, ge=1, le=120)
    candidate_pool_size: int = Field(default=120, ge=20, le=5000)
    lateral_length_ft: float = Field(default=7500, gt=0)
    bearing_deg: float = Field(default=90, ge=0, le=360)


class LayoutWellResult(BaseModel):
    well_id: str
    latitude: float
    longitude: float
    predicted_12mo_oil: float
    interference_score: float
    spacing_penalty: float
    density_penalty: float
    final_score_contribution: float
    used_ml_model: bool
    estimation_source: str


class LayoutSummary(BaseModel):
    layout_score: float
    total_predicted_12mo_oil: float
    total_interference_score: float
    total_spacing_penalty: float
    total_density_penalty: float
    baseline_cumulative: float
    scenario_cumulative: float
    delta_cumulative: float
    impacted_leases_count: int


class LayoutImpactedLease(BaseModel):
    lease_id: str
    lease_name: str
    distance_m: float
    penalty_factor: float
    impacting_new_well_count: int


class TopLayoutOption(BaseModel):
    layout_rank: int
    layout_score: float
    wells: list[LayoutWellResult]


class LayoutOptimizationResponse(BaseModel):
    best_layout: list[LayoutWellResult]
    summary: LayoutSummary
    scenario_total_forecast: list[ForecastPoint]
    baseline_total_forecast: list[ForecastPoint]
    impacted_existing_leases: list[LayoutImpactedLease]
    top_layouts: list[TopLayoutOption] = []
    score_weights: dict[str, float]
    scoring_notes: str


class FeatureImportance(BaseModel):
    feature: str
    importance: float


class MlStatusResponse(BaseModel):
    model_exists: bool
    model_type: str | None = None
    trained_at: str | None = None
    training_rows: int | None = None


class MlMetricBlock(BaseModel):
    mae: float | None
    rmse: float | None
    r2: float | None


class MlMetricsResponse(BaseModel):
    model_type: str | None = None
    trained_at: str | None = None
    training_rows: int | None = None
    target_name: str | None = None
    random_split: MlMetricBlock | None = None
    time_split: MlMetricBlock | None = None
    feature_importances: list[FeatureImportance] = []
    notes: str | None = None


class MlTrainResponse(BaseModel):
    status: MlStatusResponse
    metrics: MlMetricsResponse


class MlPredictPointRequest(BaseModel):
    latitude: float
    longitude: float


class MlPredictPointResponse(BaseModel):
    predicted_12mo_oil: float
    features_used: dict[str, Any]
    model_info: dict[str, Any]


class ErrorResponse(BaseModel):
    detail: str
    extra: dict[str, Any] | None = None
