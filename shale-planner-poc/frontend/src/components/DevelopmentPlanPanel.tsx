import { useMemo } from 'react';
import type { LayoutOptimizationRequest, LayoutOptimizationResponse } from '../types/api';
import { formatNumber, formatPercent } from '../utils/format';
import ProductionChart from './ProductionChart';

type DevelopmentPlanPanelProps = {
  form: LayoutOptimizationRequest;
  onFormChange: (next: LayoutOptimizationRequest) => void;
  onApplyMapBounds: () => void;
  onOptimize: () => Promise<void>;
  onClear: () => void;
  result: LayoutOptimizationResponse | null;
  loading: boolean;
  error: string | null;
};

export default function DevelopmentPlanPanel({
  form,
  onFormChange,
  onApplyMapBounds,
  onOptimize,
  onClear,
  result,
  loading,
  error,
}: DevelopmentPlanPanelProps) {
  const baselineVsScenario = useMemo(() => {
    if (!result) return [];
    const map = new Map<string, { date: string; baseline: number; scenario: number }>();
    for (const row of result.baseline_total_forecast) {
      map.set(row.date, { date: row.date, baseline: row.oil_volume_bbl, scenario: 0 });
    }
    for (const row of result.scenario_total_forecast) {
      const existing = map.get(row.date);
      if (existing) {
        existing.scenario = row.oil_volume_bbl;
      } else {
        map.set(row.date, { date: row.date, baseline: 0, scenario: row.oil_volume_bbl });
      }
    }
    return Array.from(map.values());
  }, [result]);

  const onSubmit = async (event: React.FormEvent) => {
    event.preventDefault();
    await onOptimize();
  };

  return (
    <div className="panel-block">
      <h3>Development Plan</h3>
      <p className="small-note">
        Optimize multiple future wells jointly under current assumptions. This is a model-based planning aid, not a
        true field-development optimum.
      </p>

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
          Number of New Wells
          <input
            type="number"
            min={1}
            max={20}
            value={form.num_new_wells}
            onChange={(e) => onFormChange({ ...form, num_new_wells: Number(e.target.value) })}
          />
        </label>
        <label>
          Minimum Spacing (m)
          <input
            type="number"
            min={100}
            value={form.minimum_spacing_m}
            onChange={(e) => onFormChange({ ...form, minimum_spacing_m: Number(e.target.value) })}
          />
        </label>
        <label>
          Interference Radius (m)
          <input
            type="number"
            min={100}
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
          Candidate Pool Size
          <input
            type="number"
            min={20}
            max={5000}
            value={form.candidate_pool_size}
            onChange={(e) => onFormChange({ ...form, candidate_pool_size: Number(e.target.value) })}
          />
        </label>
        <label>
          Lateral Length (ft)
          <input
            type="number"
            min={1000}
            value={form.lateral_length_ft}
            onChange={(e) => onFormChange({ ...form, lateral_length_ft: Number(e.target.value) })}
          />
        </label>
        <label>
          Bearing (deg)
          <input
            type="number"
            min={0}
            max={360}
            value={form.bearing_deg}
            onChange={(e) => onFormChange({ ...form, bearing_deg: Number(e.target.value) })}
          />
        </label>

        <div className="button-row">
          <button type="submit" disabled={loading}>
            {loading ? 'Optimizing...' : 'Optimize Layout'}
          </button>
          <button type="button" className="secondary" onClick={onClear}>
            Clear Layout
          </button>
        </div>
      </form>

      {error && <p className="error-text">{error}</p>}

      {result && (
        <>
          <p className="small-note">{result.scoring_notes}</p>

          <div className="meta-grid">
            <span>Wells: {result.best_layout.length}</span>
            <span>Layout Score: {formatNumber(result.summary.layout_score, 1)}</span>
            <span>Total Pred 12-mo: {formatNumber(result.summary.total_predicted_12mo_oil)} bbl</span>
            <span>Total Interference: {formatNumber(result.summary.total_interference_score, 1)}</span>
            <span>Total Spacing Penalty: {formatNumber(result.summary.total_spacing_penalty, 1)}</span>
            <span>Total Density Penalty: {formatNumber(result.summary.total_density_penalty, 1)}</span>
            <span>Baseline Cum: {formatNumber(result.summary.baseline_cumulative)} bbl</span>
            <span>Scenario Cum: {formatNumber(result.summary.scenario_cumulative)} bbl</span>
            <span>Delta Cum: {formatNumber(result.summary.delta_cumulative)} bbl</span>
            <span>Impacted Leases: {result.summary.impacted_leases_count}</span>
          </div>

          <p className="small-note">
            Weights: interference {result.score_weights.interference_weight}, spacing {result.score_weights.spacing_weight},
            density {result.score_weights.density_weight}
          </p>

          <ProductionChart
            title="Development Plan: Baseline vs Scenario Total"
            data={baselineVsScenario}
            xKey="date"
            series={[
              { key: 'baseline', color: '#475569', name: 'Baseline' },
              { key: 'scenario', color: '#0f766e', name: 'Scenario' },
            ]}
          />

          <h4>Optimized New Wells</h4>
          <div className="table-wrap">
            <table>
              <thead>
                <tr>
                  <th>Well</th>
                  <th>Lat</th>
                  <th>Lon</th>
                  <th>Pred 12-mo</th>
                  <th>Interf.</th>
                  <th>Spacing</th>
                  <th>Contribution</th>
                </tr>
              </thead>
              <tbody>
                {result.best_layout.map((well) => (
                  <tr key={well.well_id}>
                    <td>{well.well_id}</td>
                    <td>{well.latitude.toFixed(5)}</td>
                    <td>{well.longitude.toFixed(5)}</td>
                    <td>{formatNumber(well.predicted_12mo_oil)}</td>
                    <td>{formatNumber(well.interference_score, 1)}</td>
                    <td>{formatNumber(well.spacing_penalty, 1)}</td>
                    <td>{formatNumber(well.final_score_contribution, 1)}</td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>

          <h4>Impacted Existing Leases</h4>
          {result.impacted_existing_leases.length === 0 && <p className="small-note">No impacted leases at this radius.</p>}
          {result.impacted_existing_leases.length > 0 && (
            <ul className="impact-list">
              {result.impacted_existing_leases.slice(0, 12).map((impact) => (
                <li key={impact.lease_id}>
                  {impact.lease_name} ({impact.lease_id}) - {formatNumber(impact.distance_m)} m, penalty{' '}
                  {formatPercent(impact.penalty_factor)}
                </li>
              ))}
            </ul>
          )}

          {result.top_layouts.length > 1 && (
            <>
              <h4>Alternative Layouts</h4>
              <ul className="impact-list">
                {result.top_layouts.slice(1).map((layout) => (
                  <li key={layout.layout_rank}>
                    Rank {layout.layout_rank}: score {formatNumber(layout.layout_score, 1)} with {layout.wells.length} wells
                  </li>
                ))}
              </ul>
            </>
          )}
        </>
      )}
    </div>
  );
}
