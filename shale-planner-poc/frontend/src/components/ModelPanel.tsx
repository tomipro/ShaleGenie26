import type { MlMetricsResponse, MlStatusResponse } from '../types/api';
import { formatNumber } from '../utils/format';

type ModelPanelProps = {
  status: MlStatusResponse | null;
  metrics: MlMetricsResponse | null;
  loading: boolean;
  training: boolean;
  error: string | null;
  onTrain: () => Promise<unknown>;
  onRefresh: () => Promise<void>;
};

function formatMetric(value: number | null | undefined) {
  if (value === null || value === undefined || Number.isNaN(value)) {
    return 'N/A';
  }
  return formatNumber(value, 2);
}

export default function ModelPanel({
  status,
  metrics,
  loading,
  training,
  error,
  onTrain,
  onRefresh,
}: ModelPanelProps) {
  const topImportance = (metrics?.feature_importances ?? []).slice(0, 5);

  return (
    <div className="panel-block">
      <div className="panel-title-row">
        <h3>Model</h3>
        <div className="button-row-inline">
          <button type="button" className="secondary" onClick={() => void onRefresh()} disabled={loading}>
            Refresh
          </button>
          <button type="button" onClick={() => void onTrain()} disabled={training}>
            {training ? 'Training...' : status?.model_exists ? 'Retrain Model' : 'Train Model'}
          </button>
        </div>
      </div>

      {error && <p className="error-text">{error}</p>}

      <div className="meta-grid">
        <span>Model Exists: {status?.model_exists ? 'Yes' : 'No'}</span>
        <span>Model Type: {status?.model_type ?? 'N/A'}</span>
        <span>Training Leases: {status?.training_rows ?? 'N/A'}</span>
        <span>Trained At: {status?.trained_at ?? 'N/A'}</span>
      </div>

      <p className="small-note">
        This model predicts 12-month cumulative oil from historical analog leases and local spatial context.
        It does not infer true subsurface physics.
      </p>

      <h4>Validation Metrics</h4>
      <div className="meta-grid">
        <span>Random MAE: {formatMetric(metrics?.random_split?.mae)}</span>
        <span>Random RMSE: {formatMetric(metrics?.random_split?.rmse)}</span>
        <span>Random R²: {formatMetric(metrics?.random_split?.r2)}</span>
        <span>Time MAE: {formatMetric(metrics?.time_split?.mae)}</span>
        <span>Time RMSE: {formatMetric(metrics?.time_split?.rmse)}</span>
        <span>Time R²: {formatMetric(metrics?.time_split?.r2)}</span>
      </div>

      <h4>Top Feature Importances</h4>
      {topImportance.length === 0 && <p className="small-note">No importances available until training completes.</p>}
      {topImportance.length > 0 && (
        <ul className="impact-list">
          {topImportance.map((row) => (
            <li key={row.feature}>
              {row.feature}: {formatNumber(row.importance, 4)}
            </li>
          ))}
        </ul>
      )}

      {metrics?.notes && <p className="small-note">{metrics.notes}</p>}
    </div>
  );
}
