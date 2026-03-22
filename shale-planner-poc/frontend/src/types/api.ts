export type LeaseSummary = {
  lease_id: string;
  lease_name: string;
  operator?: string | null;
  county?: string | null;
  field_name?: string | null;
  latitude: number;
  longitude: number;
  total_oil_observed_bbl: number;
};

export type LeasesResponse = {
  leases: LeaseSummary[];
  summary: {
    lease_count: number;
    total_oil_observed_bbl: number;
  };
};

export type ProductionPoint = {
  date: string;
  oil_volume_bbl: number;
  gas_volume_mcf: number;
};

export type FitPoint = {
  date: string;
  observed_oil_bbl: number;
  fitted_oil_bbl: number;
};

export type ForecastPoint = {
  date: string;
  oil_volume_bbl: number;
};

export type LeaseDetailsResponse = {
  lease: LeaseSummary;
  monthly_production: ProductionPoint[];
  observed_vs_fit: FitPoint[];
  forecast: ForecastPoint[];
  decline_summary: {
    method: string;
    fallback_used: boolean;
    qi: number;
    decline_rate_monthly: number;
    observed_cumulative_bbl: number;
    forecast_cumulative_bbl: number;
    eur_bbl: number;
  };
};

export type ScenarioRequest = {
  new_well: {
    latitude: number;
    longitude: number;
    lateral_length_ft: number;
    bearing_deg: number;
  };
  interference_radius_m: number;
  penalty_strength: number;
  months_forecast: number;
};

export type ScenarioResponse = {
  new_well_forecast: ForecastPoint[];
  baseline_total_forecast: ForecastPoint[];
  scenario_total_forecast: ForecastPoint[];
  impacted_leases: {
    lease_id: string;
    lease_name: string;
    distance_m: number;
    penalty_factor: number;
  }[];
  new_well_prediction: {
    predicted_12mo_oil: number;
    source: string;
    used_ml_model: boolean;
    features_used?: Record<string, unknown> | null;
  };
  summary: {
    cumulative_new_well_bbl: number;
    cumulative_baseline_bbl: number;
    cumulative_scenario_bbl: number;
    cumulative_delta_bbl: number;
    impacted_lease_count: number;
    comparables_used: number;
    comparables_source: string;
    predicted_12mo_oil: number;
    interference_score: number;
    decline_rate_monthly_assumed: number;
  };
};

export type OptimizationRequest = {
  bbox: {
    min_lat: number;
    min_lon: number;
    max_lat: number;
    max_lon: number;
  };
  interference_radius_m: number;
  penalty_strength: number;
  months_forecast: number;
  num_candidates: number;
};

export type OptimizationCandidate = {
  latitude: number;
  longitude: number;
  score: number;
  final_score: number;
  predicted_12mo_oil: number;
  interference_score: number;
  spacing_penalty: number;
  nearest_distance_m: number;
  estimated_cumulative_bbl: number;
  effective_cumulative_bbl: number;
  total_penalty_factor: number;
  comparables_used: number;
  estimation_source: string;
  used_ml_model: boolean;
};

export type OptimizationResponse = {
  best_point: OptimizationCandidate;
  top_candidates: OptimizationCandidate[];
  scoring_notes: string;
  score_weights: {
    interference_penalty_weight: number;
    spacing_penalty_weight: number;
  };
};

export type LayoutOptimizationRequest = {
  bbox: {
    min_lat: number;
    min_lon: number;
    max_lat: number;
    max_lon: number;
  };
  num_new_wells: number;
  minimum_spacing_m: number;
  interference_radius_m: number;
  penalty_strength: number;
  months_forecast: number;
  candidate_pool_size: number;
  lateral_length_ft: number;
  bearing_deg: number;
};

export type LayoutWellResult = {
  well_id: string;
  latitude: number;
  longitude: number;
  predicted_12mo_oil: number;
  interference_score: number;
  spacing_penalty: number;
  density_penalty: number;
  final_score_contribution: number;
  used_ml_model: boolean;
  estimation_source: string;
};

export type LayoutSummary = {
  layout_score: number;
  total_predicted_12mo_oil: number;
  total_interference_score: number;
  total_spacing_penalty: number;
  total_density_penalty: number;
  baseline_cumulative: number;
  scenario_cumulative: number;
  delta_cumulative: number;
  impacted_leases_count: number;
};

export type LayoutImpactedLease = {
  lease_id: string;
  lease_name: string;
  distance_m: number;
  penalty_factor: number;
  impacting_new_well_count: number;
};

export type TopLayoutOption = {
  layout_rank: number;
  layout_score: number;
  wells: LayoutWellResult[];
};

export type LayoutOptimizationResponse = {
  best_layout: LayoutWellResult[];
  summary: LayoutSummary;
  scenario_total_forecast: ForecastPoint[];
  baseline_total_forecast: ForecastPoint[];
  impacted_existing_leases: LayoutImpactedLease[];
  top_layouts: TopLayoutOption[];
  score_weights: {
    interference_weight: number;
    spacing_weight: number;
    density_weight: number;
  };
  scoring_notes: string;
};

export type MlStatusResponse = {
  model_exists: boolean;
  model_type?: string | null;
  trained_at?: string | null;
  training_rows?: number | null;
};

export type MlMetricBlock = {
  mae?: number | null;
  rmse?: number | null;
  r2?: number | null;
};

export type FeatureImportance = {
  feature: string;
  importance: number;
};

export type MlMetricsResponse = {
  model_type?: string | null;
  trained_at?: string | null;
  training_rows?: number | null;
  target_name?: string | null;
  random_split?: MlMetricBlock | null;
  time_split?: MlMetricBlock | null;
  feature_importances: FeatureImportance[];
  notes?: string | null;
};

export type MlTrainResponse = {
  status: MlStatusResponse;
  metrics: MlMetricsResponse;
};

export type MlPredictPointResponse = {
  predicted_12mo_oil: number;
  features_used: Record<string, unknown>;
  model_info: Record<string, unknown>;
};

export type HealthResponse = {
  status: string;
  data_loaded: boolean;
  message: string;
};
