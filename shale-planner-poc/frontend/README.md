# Frontend (React + Vite)

The frontend visualizes lease data on a map, lets you run a hypothetical new-well scenario, suggests a candidate point, optimizes multi-well development layouts, and exposes model diagnostics/training controls.

## Run

```bash
cd frontend
npm install
npm run dev
```

Default dev URL: `http://localhost:5173`

## API Base URL

The frontend uses:
- `VITE_API_BASE_URL` environment variable if set
- fallback: `http://localhost:8000`

You can create `.env` in `frontend/`:

```bash
VITE_API_BASE_URL=http://localhost:8000
```

## UI Structure

- `pages/HomePage.tsx`: app composition and state wiring
- `components/MapView.tsx`: lease markers, scenario well marker, radius, best-point marker
- `components/LeaseDetailsPanel.tsx`: selected lease metadata and decline chart
- `components/ScenarioPanel.tsx`: scenario controls/results + ML/fallback source labels
- `components/OptimizationPanel.tsx`: optimization controls/results with score breakdown
- `components/DevelopmentPlanPanel.tsx`: multi-well layout optimization controls/results
- `components/ModelPanel.tsx`: model status, training button, validation metrics, feature importances
- `components/SummaryCards.tsx`: top KPIs
- `hooks/useModel.ts`: `/ml/*` endpoints integration
- `hooks/useLayoutOptimization.ts`: `/optimization/layout` integration
- `hooks/useLeases.ts`, `hooks/useScenario.ts`, `hooks/useOptimization.ts`: core app API hooks
