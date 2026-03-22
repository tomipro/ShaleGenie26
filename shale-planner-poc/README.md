# ShaleGenie26 - Shale Well Development Planner (POC)

ShaleGenie26 is a proof-of-concept web app for simple shale development planning using lease-level Texas-style production/location data.

The app:
- loads local lease + production CSV files
- visualizes leases on a map
- shows selected lease decline fit and EUR estimate
- lets you add a hypothetical horizontal well
- predicts new-well 12-month productivity with a supervised ML model (or fallback analog)
- simulates simple interference impacts
- suggests a "best" candidate point under a transparent scoring model
- optimizes a multi-well development layout with spacing/interference/density penalties

This is intentionally lightweight and explicit, not a full reservoir simulator.

## Architecture

- Frontend: React + TypeScript + Vite
- Map: React Leaflet
- Charts: Recharts
- Backend: FastAPI + Pandas + NumPy + scikit-learn
- Geospatial distance: haversine formula (no heavy GIS dependency)

## Folder Structure

```text
/shale-planner-poc
  /backend
    app/
      main.py
      api/
      core/
      models/
      services/
      utils/
    data/
      raw/
      processed/
    requirements.txt
    .env.example
    README.md

  /frontend
    src/
      api/
      components/
      hooks/
      pages/
      types/
      utils/
      App.tsx
      main.tsx
      styles.css
    index.html
    package.json
    vite.config.ts
    README.md

  README.md
```

## Run Locally

### 1. Backend

```bash
cd backend
python3 -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
uvicorn app.main:app --reload
```

Backend URL: `http://localhost:8000`

### 2. Frontend

In a new terminal:

```bash
cd frontend
npm install
npm run dev
```

Frontend URL: `http://localhost:5173`

## ML workflow

1. Open the app.
2. In the **Model** panel click **Train Model**.
3. Review MAE/RMSE/R² and top feature importances.
4. Run Scenario/Optimization; responses will indicate whether ML or fallback analog was used.
5. Use **Development Plan** to optimize multiple future wells jointly inside a bbox.

## Mock Data

Included in `backend/data/raw/`:
- `leases_mock.csv` (80 leases)
- `production_mock.csv` (~2.8k monthly rows)

This dataset is sized so ML training and backtesting are meaningful in the POC.

## Replacing with real Texas RRC data

1. Put your CSVs in `backend/data/raw/`.
2. Ensure they contain equivalent fields for lease identity, location, date, oil, gas.
3. Update column mappings in `backend/app/services/data_loader.py`:
   - `LEASE_COLUMN_MAP`
   - `PRODUCTION_COLUMN_MAP`
4. Restart backend and retrain the model.

If optional fields (operator/county/field) are missing, API/UI will continue with reduced feature context.

## Key assumptions and limitations

- Lease-level records are used as well proxies.
- Decline fitting is exponential with empirical fallback.
- ML predicts 12-month productivity from historical analogs and spatial context.
- Interference is a simple distance-based penalty.
- Optimization is random candidate search with transparent heuristic scoring.
- Multi-well layout optimization is a greedy search under penalty weights, not a full-field simulator.
- Suggested point is conditional on assumptions and model quality, not an absolute drilling optimum.
