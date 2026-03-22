import { useEffect, useMemo, useState } from 'react';
import type { LatLngBounds } from 'leaflet';
import { apiClient } from '../api/client';
import DevelopmentPlanPanel from '../components/DevelopmentPlanPanel';
import Layout from '../components/Layout';
import LeaseDetailsPanel from '../components/LeaseDetailsPanel';
import MapView from '../components/MapView';
import ModelPanel from '../components/ModelPanel';
import OptimizationPanel from '../components/OptimizationPanel';
import ScenarioPanel from '../components/ScenarioPanel';
import SummaryCards from '../components/SummaryCards';
import { useLayoutOptimization } from '../hooks/useLayoutOptimization';
import { useLeases } from '../hooks/useLeases';
import { useModel } from '../hooks/useModel';
import { useOptimization } from '../hooks/useOptimization';
import { useScenario } from '../hooks/useScenario';
import type { HealthResponse, LayoutOptimizationRequest, OptimizationRequest, ScenarioRequest } from '../types/api';

const defaultScenario: ScenarioRequest = {
  new_well: {
    latitude: 31.95,
    longitude: -102.0,
    lateral_length_ft: 7500,
    bearing_deg: 90,
  },
  interference_radius_m: 3000,
  penalty_strength: 0.2,
  months_forecast: 24,
};

const defaultOptimization: OptimizationRequest = {
  bbox: {
    min_lat: 31.75,
    min_lon: -102.25,
    max_lat: 32.25,
    max_lon: -101.75,
  },
  interference_radius_m: 3000,
  penalty_strength: 0.2,
  months_forecast: 24,
  num_candidates: 120,
};

const defaultLayoutOptimization: LayoutOptimizationRequest = {
  bbox: {
    min_lat: 31.75,
    min_lon: -102.25,
    max_lat: 32.25,
    max_lon: -101.75,
  },
  num_new_wells: 3,
  minimum_spacing_m: 1200,
  interference_radius_m: 3000,
  penalty_strength: 0.2,
  months_forecast: 24,
  candidate_pool_size: 120,
  lateral_length_ft: 7500,
  bearing_deg: 90,
};

export default function HomePage() {
  const {
    leases,
    leaseCount,
    totalOilObserved,
    selectedLeaseId,
    setSelectedLeaseId,
    selectedLeaseDetails,
    loadingLeases,
    loadingDetails,
    error: leaseError,
  } = useLeases();

  const scenario = useScenario();
  const optimization = useOptimization();
  const layoutOptimization = useLayoutOptimization();
  const model = useModel();

  const [scenarioForm, setScenarioForm] = useState<ScenarioRequest>(defaultScenario);
  const [optimizationForm, setOptimizationForm] = useState<OptimizationRequest>(defaultOptimization);
  const [layoutForm, setLayoutForm] = useState<LayoutOptimizationRequest>(defaultLayoutOptimization);
  const [placementMode, setPlacementMode] = useState(false);
  const [healthError, setHealthError] = useState<string | null>(null);
  const [mapBounds, setMapBounds] = useState<LatLngBounds | null>(null);

  useEffect(() => {
    const checkHealth = async () => {
      try {
        const res = await apiClient.get<HealthResponse>('/health');
        if (!res.data_loaded) {
          setHealthError(`Backend started, but data is not loaded: ${res.message}`);
        }
      } catch (err) {
        setHealthError(err instanceof Error ? err.message : 'Could not reach backend /health');
      }
    };

    void checkHealth();
  }, []);

  useEffect(() => {
    if (!leases.length) return;

    const lats = leases.map((lease) => lease.latitude);
    const lons = leases.map((lease) => lease.longitude);
    const bbox = {
      min_lat: Math.min(...lats) - 0.05,
      min_lon: Math.min(...lons) - 0.05,
      max_lat: Math.max(...lats) + 0.05,
      max_lon: Math.max(...lons) + 0.05,
    };

    setOptimizationForm((prev) => ({
      ...prev,
      bbox,
    }));

    setLayoutForm((prev) => ({
      ...prev,
      bbox,
    }));
  }, [leases]);

  const applyMapBoundsToSinglePoint = () => {
    if (!mapBounds) return;
    const southWest = mapBounds.getSouthWest();
    const northEast = mapBounds.getNorthEast();

    setOptimizationForm((prev) => ({
      ...prev,
      bbox: {
        min_lat: southWest.lat,
        min_lon: southWest.lng,
        max_lat: northEast.lat,
        max_lon: northEast.lng,
      },
    }));
  };

  const applyMapBoundsToLayout = () => {
    if (!mapBounds) return;
    const southWest = mapBounds.getSouthWest();
    const northEast = mapBounds.getNorthEast();

    setLayoutForm((prev) => ({
      ...prev,
      bbox: {
        min_lat: southWest.lat,
        min_lon: southWest.lng,
        max_lat: northEast.lat,
        max_lon: northEast.lng,
      },
    }));
  };

  const runScenario = async () => {
    await scenario.runScenario(scenarioForm);
  };

  const runOptimization = async () => {
    await optimization.suggest(optimizationForm);
  };

  const runLayoutOptimization = async () => {
    await layoutOptimization.optimizeLayout(layoutForm);
  };

  const eurOrScenario = useMemo(() => {
    if (layoutOptimization.result) {
      return layoutOptimization.result.summary.scenario_cumulative;
    }
    if (scenario.result) {
      return scenario.result.summary.cumulative_scenario_bbl;
    }
    if (selectedLeaseDetails) {
      return selectedLeaseDetails.decline_summary.eur_bbl;
    }
    return 0;
  }, [layoutOptimization.result, scenario.result, selectedLeaseDetails]);

  const impactedLeaseCount = layoutOptimization.result
    ? layoutOptimization.result.summary.impacted_leases_count
    : (scenario.result?.summary.impacted_lease_count ?? 0);

  return (
    <Layout
      top={
        <SummaryCards
          leaseCount={leaseCount}
          totalOilObservedBbl={totalOilObserved}
          eurOrScenarioBbl={eurOrScenario}
          impactedLeases={impactedLeaseCount}
        />
      }
      left={
        <>
          {(healthError || leaseError) && <div className="banner-error">{healthError ?? leaseError}</div>}
          {loadingLeases && <div className="banner-info">Loading leases...</div>}
          <MapView
            leases={leases}
            selectedLeaseId={selectedLeaseId}
            onSelectLease={(leaseId) => setSelectedLeaseId(leaseId)}
            placementMode={placementMode}
            onMapClickForScenario={(latitude, longitude) => {
              setScenarioForm((prev) => ({
                ...prev,
                new_well: {
                  ...prev.new_well,
                  latitude,
                  longitude,
                },
              }));
            }}
            scenarioPoint={{
              latitude: scenarioForm.new_well.latitude,
              longitude: scenarioForm.new_well.longitude,
            }}
            interferenceRadiusM={scenarioForm.interference_radius_m}
            bestPoint={optimization.result?.best_point ?? null}
            topCandidates={optimization.result?.top_candidates ?? []}
            developmentLayoutWells={layoutOptimization.result?.best_layout ?? []}
            developmentInterferenceRadiusM={layoutOptimization.result ? layoutForm.interference_radius_m : null}
            onBoundsChange={setMapBounds}
          />
        </>
      }
      right={
        <div className="panel-stack">
          <LeaseDetailsPanel
            details={selectedLeaseDetails}
            loading={loadingDetails}
            error={leaseError}
          />

          <ScenarioPanel
            form={scenarioForm}
            onFormChange={setScenarioForm}
            onRun={runScenario}
            onClear={scenario.clear}
            result={scenario.result}
            loading={scenario.loading}
            error={scenario.error}
            placementMode={placementMode}
            onTogglePlacementMode={setPlacementMode}
          />

          <OptimizationPanel
            form={optimizationForm}
            onFormChange={setOptimizationForm}
            onApplyMapBounds={applyMapBoundsToSinglePoint}
            onSuggest={runOptimization}
            loading={optimization.loading}
            error={optimization.error}
            result={optimization.result}
            onClear={optimization.clear}
          />

          <DevelopmentPlanPanel
            form={layoutForm}
            onFormChange={setLayoutForm}
            onApplyMapBounds={applyMapBoundsToLayout}
            onOptimize={runLayoutOptimization}
            onClear={layoutOptimization.clear}
            loading={layoutOptimization.loading}
            error={layoutOptimization.error}
            result={layoutOptimization.result}
          />

          <ModelPanel
            status={model.status}
            metrics={model.metrics}
            loading={model.loading}
            training={model.training}
            error={model.error}
            onTrain={model.train}
            onRefresh={model.refresh}
          />
        </div>
      }
    />
  );
}
