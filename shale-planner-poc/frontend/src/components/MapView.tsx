import { useEffect } from 'react';
import { Circle, CircleMarker, MapContainer, TileLayer, useMapEvents } from 'react-leaflet';
import type { LatLngBounds } from 'leaflet';
import type { LayoutWellResult, LeaseSummary, OptimizationCandidate } from '../types/api';

type MapViewProps = {
  leases: LeaseSummary[];
  selectedLeaseId: string | null;
  onSelectLease: (leaseId: string) => void;
  placementMode: boolean;
  onMapClickForScenario: (lat: number, lon: number) => void;
  scenarioPoint: { latitude: number; longitude: number } | null;
  interferenceRadiusM: number;
  bestPoint: OptimizationCandidate | null;
  topCandidates: OptimizationCandidate[];
  developmentLayoutWells: LayoutWellResult[];
  developmentInterferenceRadiusM: number | null;
  onBoundsChange: (bounds: LatLngBounds) => void;
};

function MapEvents({
  placementMode,
  onMapClickForScenario,
  onBoundsChange,
}: {
  placementMode: boolean;
  onMapClickForScenario: (lat: number, lon: number) => void;
  onBoundsChange: (bounds: LatLngBounds) => void;
}) {
  const map = useMapEvents({
    click(event) {
      if (placementMode) {
        onMapClickForScenario(event.latlng.lat, event.latlng.lng);
      }
    },
    moveend(event) {
      onBoundsChange(event.target.getBounds());
    },
    zoomend(event) {
      onBoundsChange(event.target.getBounds());
    },
  });

  useEffect(() => {
    onBoundsChange(map.getBounds());
  }, [map, onBoundsChange]);

  return null;
}

export default function MapView({
  leases,
  selectedLeaseId,
  onSelectLease,
  placementMode,
  onMapClickForScenario,
  scenarioPoint,
  interferenceRadiusM,
  bestPoint,
  topCandidates,
  developmentLayoutWells,
  developmentInterferenceRadiusM,
  onBoundsChange,
}: MapViewProps) {
  const center: [number, number] = leases.length
    ? [leases[0].latitude, leases[0].longitude]
    : [31.95, -102.0];

  return (
    <div className="map-wrap">
      <MapContainer center={center} zoom={9} scrollWheelZoom style={{ height: '100%', width: '100%' }}>
        <TileLayer
          attribution='&copy; <a href="https://www.openstreetmap.org/copyright">OpenStreetMap</a> contributors'
          url="https://{s}.tile.openstreetmap.org/{z}/{x}/{y}.png"
        />

        <MapEvents
          placementMode={placementMode}
          onMapClickForScenario={onMapClickForScenario}
          onBoundsChange={onBoundsChange}
        />

        {leases.map((lease) => (
          <CircleMarker
            key={lease.lease_id}
            center={[lease.latitude, lease.longitude]}
            radius={selectedLeaseId === lease.lease_id ? 8 : 6}
            pathOptions={{
              color: selectedLeaseId === lease.lease_id ? '#b91c1c' : '#334155',
              fillColor: selectedLeaseId === lease.lease_id ? '#ef4444' : '#94a3b8',
              fillOpacity: 0.9,
            }}
            eventHandlers={{
              click: () => onSelectLease(lease.lease_id),
            }}
          />
        ))}

        {scenarioPoint && (
          <>
            <CircleMarker
              center={[scenarioPoint.latitude, scenarioPoint.longitude]}
              radius={8}
              pathOptions={{ color: '#2563eb', fillColor: '#3b82f6', fillOpacity: 0.9 }}
            />
            <Circle
              center={[scenarioPoint.latitude, scenarioPoint.longitude]}
              radius={interferenceRadiusM}
              pathOptions={{ color: '#3b82f6', dashArray: '6 6' }}
            />
          </>
        )}

        {topCandidates.map((candidate, idx) => (
          <CircleMarker
            key={`${candidate.latitude}-${candidate.longitude}-${idx}`}
            center={[candidate.latitude, candidate.longitude]}
            radius={4}
            pathOptions={{ color: '#f59e0b', fillColor: '#fbbf24', fillOpacity: 0.7 }}
          />
        ))}

        {bestPoint && (
          <CircleMarker
            center={[bestPoint.latitude, bestPoint.longitude]}
            radius={9}
            pathOptions={{ color: '#065f46', fillColor: '#10b981', fillOpacity: 0.95 }}
          />
        )}

        {developmentLayoutWells.map((well) => (
          <CircleMarker
            key={well.well_id}
            center={[well.latitude, well.longitude]}
            radius={8}
            pathOptions={{ color: '#7c2d12', fillColor: '#f97316', fillOpacity: 0.9 }}
          />
        ))}

        {developmentInterferenceRadiusM !== null &&
          developmentLayoutWells.map((well) => (
            <Circle
              key={`${well.well_id}-radius`}
              center={[well.latitude, well.longitude]}
              radius={developmentInterferenceRadiusM}
              pathOptions={{ color: '#f97316', dashArray: '4 6' }}
            />
          ))}
      </MapContainer>

      <div className="legend">
        <span><i className="dot lease" /> Lease</span>
        <span><i className="dot selected" /> Selected Lease</span>
        <span><i className="dot scenario" /> Scenario Well</span>
        <span><i className="dot best" /> Suggested Best Point</span>
        <span><i className="dot devplan" /> Development Plan Well</span>
      </div>
    </div>
  );
}
