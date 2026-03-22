import { formatNumber } from '../utils/format';

type SummaryCardsProps = {
  leaseCount: number;
  totalOilObservedBbl: number;
  eurOrScenarioBbl: number;
  impactedLeases: number;
};

export default function SummaryCards({
  leaseCount,
  totalOilObservedBbl,
  eurOrScenarioBbl,
  impactedLeases,
}: SummaryCardsProps) {
  return (
    <div className="summary-grid">
      <article className="summary-card">
        <h3>Leases</h3>
        <p>{formatNumber(leaseCount)}</p>
      </article>
      <article className="summary-card">
        <h3>Total Observed Oil (bbl)</h3>
        <p>{formatNumber(totalOilObservedBbl)}</p>
      </article>
      <article className="summary-card">
        <h3>Selected EUR / Scenario Cum (bbl)</h3>
        <p>{formatNumber(eurOrScenarioBbl)}</p>
      </article>
      <article className="summary-card">
        <h3>Impacted Leases</h3>
        <p>{formatNumber(impactedLeases)}</p>
      </article>
    </div>
  );
}
