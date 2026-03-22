import type { LeaseDetailsResponse } from '../types/api';
import { formatNumber } from '../utils/format';
import ProductionChart from './ProductionChart';

type LeaseDetailsPanelProps = {
  details: LeaseDetailsResponse | null;
  loading: boolean;
  error: string | null;
};

export default function LeaseDetailsPanel({ details, loading, error }: LeaseDetailsPanelProps) {
  if (loading) {
    return <div className="panel-block">Loading selected lease...</div>;
  }

  if (error) {
    return <div className="panel-block error-text">{error}</div>;
  }

  if (!details) {
    return <div className="panel-block">Select a lease on the map to inspect production and decline fit.</div>;
  }

  const chartData = details.observed_vs_fit.map((row) => ({
    date: row.date,
    observed: row.observed_oil_bbl,
    fitted: row.fitted_oil_bbl,
  }));
  for (const row of details.forecast) {
    chartData.push({
      date: row.date,
      observed: null as unknown as number,
      fitted: row.oil_volume_bbl,
    });
  }

  return (
    <div className="panel-block">
      <h3>Selected Lease</h3>
      <div className="meta-grid">
        <span>ID: {details.lease.lease_id}</span>
        <span>Name: {details.lease.lease_name}</span>
        <span>Operator: {details.lease.operator ?? 'N/A'}</span>
        <span>County: {details.lease.county ?? 'N/A'}</span>
        <span>Field: {details.lease.field_name ?? 'N/A'}</span>
      </div>

      <ProductionChart
        title="Observed vs Decline Fit"
        data={chartData}
        xKey="date"
        series={[
          { key: 'observed', color: '#0f766e', name: 'Observed oil' },
          { key: 'fitted', color: '#d97706', name: 'Fitted/forecast oil', dashed: true },
        ]}
      />

      <p className="small-note">
        Fit method: <strong>{details.decline_summary.method}</strong>. Fallback used:{' '}
        <strong>{details.decline_summary.fallback_used ? 'yes' : 'no'}</strong>. Estimated EUR:{' '}
        <strong>{formatNumber(details.decline_summary.eur_bbl)} bbl</strong>.
      </p>
    </div>
  );
}
