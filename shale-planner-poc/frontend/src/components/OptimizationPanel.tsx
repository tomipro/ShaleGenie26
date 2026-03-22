import type { OptimizationRequest, OptimizationResponse } from '../types/api';
import { formatNumber, formatPercent } from '../utils/format';

type OptimizationPanelProps = {
  form: OptimizationRequest;
  onFormChange: (next: OptimizationRequest) => void;
  onApplyMapBounds: () => void;
  onSuggest: () => Promise<void>;
  loading: boolean;
  error: string | null;
  result: OptimizationResponse | null;
  onClear: () => void;
};

export default function OptimizationPanel({
  form,
  onFormChange,
  onApplyMapBounds,
  onSuggest,
  loading,
  error,
  result,
  onClear,
}: OptimizationPanelProps) {
  const onSubmit = async (event: React.FormEvent) => {
    event.preventDefault();
    await onSuggest();
  };

  return (
    <div className="panel-block">
      <h3>Optimization</h3>

      <form className="form-grid" onSubmit={onSubmit}>
        <div className="button-row">
          <button type="button" className="secondary" onClick={onApplyMapBounds}>
            Use Current Map Bounds
          </button>
        </div>

        <label>
          Min Lat
          <input
            type="number"
            step="0.0001"
            value={form.bbox.min_lat}
            onChange={(e) =>
              onFormChange({
                ...form,
                bbox: { ...form.bbox, min_lat: Number(e.target.value) },
              })
            }
          />
        </label>
        <label>
          Min Lon
          <input
            type="number"
            step="0.0001"
            value={form.bbox.min_lon}
            onChange={(e) =>
              onFormChange({
                ...form,
                bbox: { ...form.bbox, min_lon: Number(e.target.value) },
              })
            }
          />
        </label>
        <label>
          Max Lat
          <input
            type="number"
            step="0.0001"
            value={form.bbox.max_lat}
            onChange={(e) =>
              onFormChange({
                ...form,
                bbox: { ...form.bbox, max_lat: Number(e.target.value) },
              })
            }
          />
        </label>
        <label>
          Max Lon
          <input
            type="number"
            step="0.0001"
            value={form.bbox.max_lon}
            onChange={(e) =>
              onFormChange({
                ...form,
                bbox: { ...form.bbox, max_lon: Number(e.target.value) },
              })
            }
          />
        </label>
        <label>
          Interference Radius (m)
          <input
            type="number"
            value={form.interference_radius_m}
            onChange={(e) => onFormChange({ ...form, interference_radius_m: Number(e.target.value) })}
          />
        </label>
        <label>
          Penalty Strength (0-1)
          <input
            type="number"
            min={0}
            max={1}
            step="0.01"
            value={form.penalty_strength}
            onChange={(e) => onFormChange({ ...form, penalty_strength: Number(e.target.value) })}
          />
        </label>
        <label>
          Forecast Months
          <input
            type="number"
            min={1}
            max={120}
            value={form.months_forecast}
            onChange={(e) => onFormChange({ ...form, months_forecast: Number(e.target.value) })}
          />
        </label>
        <label>
          Number of Candidates
          <input
            type="number"
            min={5}
            max={2000}
            value={form.num_candidates}
            onChange={(e) => onFormChange({ ...form, num_candidates: Number(e.target.value) })}
          />
        </label>

        <div className="button-row">
          <button type="submit" disabled={loading}>
            {loading ? 'Searching...' : 'Suggest Best Point'}
          </button>
          <button type="button" className="secondary" onClick={onClear}>
            Clear Suggestion
          </button>
        </div>
      </form>

      {error && <p className="error-text">{error}</p>}

      {result && (
        <>
          <p className="small-note">{result.scoring_notes}</p>
          <div className="meta-grid">
            <span>Best Lat: {result.best_point.latitude.toFixed(5)}</span>
            <span>Best Lon: {result.best_point.longitude.toFixed(5)}</span>
            <span>Final Score: {formatNumber(result.best_point.final_score, 1)}</span>
            <span>Predicted 12-mo Oil: {formatNumber(result.best_point.predicted_12mo_oil)} bbl</span>
            <span>Interference Score: {formatNumber(result.best_point.interference_score, 1)}</span>
            <span>Spacing Penalty: {formatNumber(result.best_point.spacing_penalty, 1)}</span>
            <span>Used ML: {result.best_point.used_ml_model ? 'Yes' : 'No (fallback)'}</span>
            <span>Source: {result.best_point.estimation_source}</span>
          </div>

          <p className="small-note">
            Weights: interference {result.score_weights.interference_penalty_weight}, spacing{' '}
            {result.score_weights.spacing_penalty_weight}
          </p>

          <h4>Top Candidates</h4>
          <div className="table-wrap">
            <table>
              <thead>
                <tr>
                  <th>#</th>
                  <th>Lat</th>
                  <th>Lon</th>
                  <th>Final</th>
                  <th>Pred 12-mo</th>
                  <th>Interf.</th>
                  <th>Spacing</th>
                </tr>
              </thead>
              <tbody>
                {result.top_candidates.map((candidate, index) => (
                  <tr key={`${candidate.latitude}-${candidate.longitude}-${index}`}>
                    <td>{index + 1}</td>
                    <td>{candidate.latitude.toFixed(5)}</td>
                    <td>{candidate.longitude.toFixed(5)}</td>
                    <td>{formatNumber(candidate.final_score, 1)}</td>
                    <td>{formatNumber(candidate.predicted_12mo_oil)}</td>
                    <td>{formatNumber(candidate.interference_score, 1)}</td>
                    <td>{formatNumber(candidate.spacing_penalty, 1)}</td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>

          <p className="small-note">
            Legacy total penalty factor (distance-based): {formatPercent(result.best_point.total_penalty_factor)}.
          </p>
        </>
      )}
    </div>
  );
}
