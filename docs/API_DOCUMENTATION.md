# API Documentation

Interactive OpenAPI/Swagger documentation is automatically served by FastAPI at `http://127.0.0.1:8000/docs`.

## Endpoints

### Health & Overview
- `GET /api/health` — Service health probe.
- `GET /api/overview?city_id={id}` — Aggregated KPIs, 30-day trend, zone averages, selected model, latest forecast, and allocation summary.

### Cities
- `GET /api/cities` — List registered cities with zone/record counts.
- `POST /api/cities` — Register a new city.
- `GET /api/cities/{city_id}` — Retrieve city details.
- `PUT /api/cities/{city_id}` — Update city metadata or synthetic flag.
- `DELETE /api/cities/{city_id}` — Delete city and cascade related records.

### Zones
- `GET /api/zones?city_id={id}` — List zones (ordered by priority descending).
- `GET /api/zones/defaults` — Default priority and minimum essential ratios by zone type.
- `POST /api/zones` — Create a zone.
- `PUT /api/zones/{zone_id}` — Update zone metadata.
- `PATCH /api/zones/{zone_id}/priority` — Update zone priority level (1–5) and optional `min_essential_ratio`.
- `DELETE /api/zones/{zone_id}` — Delete a zone.

### Dataset Management
- `POST /api/datasets/preview` — Multipart CSV validation & preview (`dataset_type`: `consumption` or `zones`). Checks required columns, missing values, duplicates, dates, and numeric bounds.
- `POST /api/datasets/upload-zones` — Validate & upsert zone metadata CSV into PostgreSQL.
- `POST /api/datasets/upload-consumption` — Validate & upsert historical consumption CSV into PostgreSQL.
- `GET /api/datasets/history?city_id={id}&zone_id={id}&limit=500` — Retrieve stored consumption time series.

### Machine Learning Models
- `POST /api/models/train` — Train Baseline (7-Day Avg), Random Forest, and XGBoost on chronological Train/Validation/Test splits for a city. Selects best model by validation RMSE and saves artifact.
- `GET /api/models/evaluations?city_id={id}` — List evaluation metrics history.
- `GET /api/models/actual-vs-predicted?city_id={id}&zone_id={id}&limit=120` — Held-out test set comparison data.

### Demand Forecasting
- `POST /api/forecasts/next-day` — Predict next day's demand using saved city model and weather forecast/assumption.
- `POST /api/forecasts/next-7-days` — Recursive 7-day forecast (feeds only own prior predictions for lag features).
- `GET /api/forecasts?city_id={id}&zone_id={id}&limit=200` — List saved forecasts.

### Optimal Water Allocation
- `GET /api/allocations/baseline-demands?city_id={id}` — Retrieve latest zone predicted demands (or recent 7-day avg fallback).
- `POST /api/allocations/optimize` — Solve SciPy LP (HiGHS) priority-aware allocation with explicit shortage warnings and proportional comparison.
- `GET /api/allocations?city_id={id}&limit=20` — List saved allocation runs.

### Scenario Simulation
- `POST /api/simulations/run` — Execute Normal (100%), 10%, 25%, 50%, and optional custom supply scenarios.
- `GET /api/simulations?city_id={id}&limit=40` — List saved simulations.

### Reports (CSV Downloads)
- `GET /api/reports/forecast.csv?city_id={id}`
- `GET /api/reports/allocation.csv?city_id={id}&run_id={optional}`
- `GET /api/reports/model-performance.csv?city_id={id}`
- `GET /api/reports/scenarios.csv?city_id={id}`
