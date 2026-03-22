# Backend (FastAPI)

Backend API for ShaleGenie26 POC. It loads local CSVs, fits simple decline curves, trains a supervised ML model for 12-month productivity prediction, runs scenario simulation with interference penalties, and suggests candidate points.

## Requirements

- Python 3.11+ (tested in this workspace on Python 3.14)

## Install and Run

```bash
cd backend
python3 -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
uvicorn app.main:app --reload
```

API default URL: `http://localhost:8000`

## CSV Inputs

Expected files in `backend/data/raw/`:

- `leases_mock.csv`
- `production_mock.csv`

### Expected schema

`leases_mock.csv`
- `lease_id` (required)
- `lease_name` (required)
- `operator` (optional)
- `county` (optional)
- `field_name` (optional)
- `latitude` (required)
- `longitude` (required)

`production_mock.csv`
- `lease_id` (required)
- `date` (required, parseable date)
- `oil_volume_bbl` (required)
- `gas_volume_mcf` (required)

## Column remapping for real Texas data

Edit mapping dictionaries in:
- `app/services/data_loader.py`

Config area:
- `LEASE_COLUMN_MAP`
- `PRODUCTION_COLUMN_MAP`

These map incoming CSV columns to canonical app columns.

## ML Layer

### Target variable

The supervised model predicts:
- `target_12mo_oil_bbl`: cumulative oil production over the **first 12 production months** for each lease.

### Training dataset

Training rows are built at lease level in:
- `app/services/features.py`

Core features include:
- `latitude`, `longitude`
- `nearby_lease_count_1km`, `nearby_lease_count_3km`
- `nearby_avg_12mo_oil_1km`, `nearby_avg_12mo_oil_3km`
- `nearby_max_12mo_oil_3km`
- `nearest_lease_distance_m`
- `local_density_score`
- `county_avg_12mo_oil`, `field_avg_12mo_oil`
- categorical context (`operator`, `county`, `field_name`)

### Model choice

- `RandomForestRegressor` (single model)
- preprocessing pipeline:
  - numeric: median imputation
  - categorical: most-frequent imputation + one-hot encoding

Implementation:
- `app/services/model_training.py`
- `app/services/model_inference.py`

### Artifacts

Saved under:
- `backend/data/processed/ml_model.joblib`
- `backend/data/processed/ml_metrics.json`

## Validation / Backtesting

`POST /ml/train` computes:
- Random lease holdout metrics
  - MAE, RMSE, R²
- Time-aware split metrics
  - train on earlier first-production leases
  - test on later first-production leases

## Endpoints

- `GET /health`
- `GET /leases`
- `GET /leases/{lease_id}`
- `POST /scenario/simulate`
- `POST /optimization/suggest`
- `POST /optimization/layout`
- `GET /ml/status`
- `POST /ml/train`
- `GET /ml/metrics`
- `POST /ml/predict-point`

## Scenario/Optimization with ML

### Scenario

`POST /scenario/simulate` now:
1. predicts new-well 12-month oil via ML (if model exists)
2. falls back to analog heuristic if model unavailable
3. converts 12-month prediction to monthly decline curve
4. applies distance-based interference

### Optimization score

`POST /optimization/suggest` uses:

`final_score = predicted_12mo_oil - w_i * interference_score - w_s * spacing_penalty`

Default weights:
- `w_i = 0.5`
- `w_s = 0.25`

Configurable in `.env`:
- `INTERFERENCE_PENALTY_WEIGHT`
- `SPACING_PENALTY_WEIGHT`

### Multi-well development layout

`POST /optimization/layout` optimizes N wells jointly with a transparent layout objective:

`layout_score = total_predicted_12mo_oil - w_i * total_interference_score - w_s * spacing_penalty - w_d * overdevelopment_penalty`

What is included:
- new-well productivity from ML prediction (or analog fallback)
- interference between each new well and existing leases
- pairwise interference between new wells
- hard rejection when any pair violates minimum spacing
- soft spacing and density penalties for overdevelopment behavior

Additional weight:
- `DENSITY_PENALTY_WEIGHT` (default `0.15`)

## Notes and limitations

- Lease-level records are used as well proxies.
- ML estimates productivity from historical analogs + spatial context.
- This is not a subsurface simulator and not a guarantee of drilling outcomes.
- Optimization returns the best candidate under current feature/model/penalty assumptions.
