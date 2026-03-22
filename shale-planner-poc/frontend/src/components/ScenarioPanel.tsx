import { useMemo, useState } from 'react';
import type { ScenarioRequest, ScenarioResponse } from '../types/api';
import { formatNumber, formatPercent } from '../utils/format';
import ProductionChart from './ProductionChart';

type ScenarioPanelProps = {
  form: ScenarioRequest;
  onFormChange: (next: ScenarioRequest) => void;
  onRun: () => Promise<void>;
  onClear: () => void;
  result: ScenarioResponse | null;
  loading: boolean;
  error: string | null;
  placementMode: boolean;
  onTogglePlacementMode: (enabled: boolean) => void;
};

export default function ScenarioPanel({
  form,
  onFormChange,
  onRun,
  onClear,
  result,
  loading,
  error,
  placementMode,
  onTogglePlacementMode,
}: ScenarioPanelProps) {
  const [validationError, setValidationError] = useState<string | null>(null);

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
    setValidationError(null);

    if (!Number.isFinite(form.new_well.latitude) || !Number.isFinite(form.new_well.longitude)) {
      setValidationError('Click the map in Add Scenario Well mode, or enter valid latitude/longitude.');
      return;
    }

    if (form.penalty_strength < 0 || form.penalty_strength > 1) {
      setValidationError('Penalty strength must be between 0 and 1.');
      return;
    }

    await onRun();
  };

  return (
    <div className="panel-block">
      <div className="panel-title-row">
        <h3>New Scenario</h3>
        <label className="inline-check">
          <input
            type="checkbox"
            checked={placementMode}
            onChange={(e) => onTogglePlacementMode(e.target.checked)}
          />
          Add Scenario Well
        </label>
      </div>

      <form className="form-grid" onSubmit={onSubmit}>
        <label>
          Latitude
          <input
            type="number"
            step="0.000001"
            value={form.new_well.latitude}
            onChange={(e) =>
              onFormChange({
                ...form,
                new_well: { ...form.new_well, latitude: Number(e.target.value) },
              })
            }
          />
        </label>
        <label>
          Longitude
          <input
            type="number"
            step="0.000001"
            value={form.new_well.longitude}
            onChange={(e) =>
              onFormChange({
                ...form,
                new_well: { ...form.new_well, longitude: Number(e.target.value) },
              })
            }
          />
        </label>
        <label>
          Lateral Length (ft)
          <input
            type="number"
            value={form.new_well.lateral_length_ft}
            onChange={(e) =>
              onFormChange({
                ...form,
                new_well: { ...form.new_well, lateral_length_ft: Number(e.target.value) },
              })
            }
          />
        </label>
        <label>
          Bearing (deg)
          <input
            type="number"
            value={form.new_well.bearing_deg}
            onChange={(e) =>
              onFormChange({
                ...form,
                new_well: { ...form.new_well, bearing_deg: Number(e.target.value) },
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
            step="0.01"
            min={0}
            max={1}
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

        <div className="button-row">
          <button type="submit" disabled={loading}>
            {loading ? 'Running...' : 'Run Scenario'}
          </button>
          <button type="button" className="secondary" onClick={onClear}>
            Clear Scenario
          </button>
        </div>
      </form>

      {(validationError || error) && <p className="error-text">{validationError ?? error}</p>}

      <p className="small-note">
        Transparent assumption: scenario uses ML-estimated 12-month productivity when a model exists, otherwise
        nearby-analog fallback, then applies decline-shape and distance-based interference.
      </p>

      {result && (
        <>
          <div className="meta-grid">
            <span>Predicted 12-mo oil: {formatNumber(result.new_well_prediction.predicted_12mo_oil)} bbl</span>
            <span>Estimate Source: {result.new_well_prediction.source}</span>
            <span>Used ML: {result.new_well_prediction.used_ml_model ? 'Yes' : 'No (fallback)'}</span>
            <span>Interference Score: {formatNumber(result.summary.interference_score, 3)}</span>
          </div>

          <ProductionChart
            title="New Well Forecast"
            data={result.new_well_forecast.map((row) => ({ date: row.date, newWell: row.oil_volume_bbl }))}
            xKey="date"
            series={[{ key: 'newWell', color: '#1d4ed8', name: 'New well oil' }]}
          />

          <ProductionChart
            title="Baseline vs Scenario Total"
            data={baselineVsScenario}
            xKey="date"
            series={[
              { key: 'baseline', color: '#475569', name: 'Baseline' },
              { key: 'scenario', color: '#15803d', name: 'Scenario' },
            ]}
          />

          <div className="meta-grid">
            <span>New Well Cum: {formatNumber(result.summary.cumulative_new_well_bbl)} bbl</span>
            <span>Baseline Cum: {formatNumber(result.summary.cumulative_baseline_bbl)} bbl</span>
            <span>Scenario Cum: {formatNumber(result.summary.cumulative_scenario_bbl)} bbl</span>
            <span>Delta: {formatNumber(result.summary.cumulative_delta_bbl)} bbl</span>
            <span>Comparables Used: {result.summary.comparables_used}</span>
            <span>Comparable Source: {result.summary.comparables_source}</span>
          </div>

          <h4>Impacted Leases</h4>
          {result.impacted_leases.length === 0 && <p className="small-note">No leases impacted at this radius.</p>}
          {result.impacted_leases.length > 0 && (
            <ul className="impact-list">
              {result.impacted_leases.map((impact) => (
                <li key={impact.lease_id}>
                  {impact.lease_name} ({impact.lease_id}) - {formatNumber(impact.distance_m)} m, penalty{' '}
                  {formatPercent(impact.penalty_factor)}
                </li>
              ))}
            </ul>
          )}
        </>
      )}
    </div>
  );
}
