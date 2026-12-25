# AquaOptima — AI-Based Water Demand Prediction and Priority-Aware Optimal Water Allocation System

A complete, configurable multi-city final-year BTech CSE web application that forecasts future zone-level water demand using Machine Learning (**Random Forest**, **XGBoost**, and **7-Day Baseline**) and optimally allocates limited water supply across zones based on priority levels using **SciPy Linear Programming (HiGHS)**.

> **Synthetic Data Disclaimer:** The initial datasets provided in this repository (`DemoCity` in `data/provided/` and `SynthMetro` in `data/generated/`) are **SYNTHETIC demonstration datasets**, not real municipal water consumption or weather records. Evaluation metrics on synthetic data must not be claimed as real-world municipal accuracy without validation on actual utility data.

## Technology Stack

- **Frontend:** React.js (Vite), plain CSS (blue & white water-themed responsive dashboard), Recharts
- **Backend:** Python FastAPI, SQLAlchemy 2.x, Pydantic v2
- **Database:** PostgreSQL 17
- **Machine Learning:** Scikit-learn (`RandomForestRegressor`), XGBoost (`XGBRegressor`), Joblib
- **Optimization:** SciPy Linear Programming (`scipy.optimize.linprog`, HiGHS solver)
- **Data Processing:** Pandas, NumPy
- **Testing:** Pytest + FastAPI `TestClient`

## Project Structure

```text
Final-year-Project/
├── backend/
│   ├── app/
│   │   ├── main.py              # FastAPI entrypoint & CORS
│   │   ├── config.py            # Environment settings
│   │   ├── database.py          # SQLAlchemy PostgreSQL setup
│   │   ├── models.py            # 8 normalized ORM tables
│   │   ├── schemas.py           # Pydantic request/response schemas
│   │   ├── services/
│   │   │   ├── csv_validator.py # Schema, missing, duplicate, date & numeric checks
│   │   │   ├── ml_pipeline.py   # Chronological split, no-leakage lags, RF/XGB/Baseline
│   │   │   ├── optimizer.py     # SciPy LP allocation + shortage fallback + proportional baseline
│   │   │   └── reports.py       # CSV export helper
│   │   └── routers/             # 9 modular REST routers
│   ├── tests/                   # Unit & integration tests (CSV, ML, LP, API)
│   ├── .env.example
│   └── requirements.txt
├── frontend/
│   ├── src/
│   │   ├── pages/               # All 11 dashboard pages
│   │   ├── components/          # Sidebar, SummaryCard, ShortageBanner, PriorityBadge, Notice
│   │   ├── api.js
│   │   ├── index.css            # Clean blue & white CSS theme
│   │   └── App.jsx
│   ├── vite.config.js
│   └── package.json
├── data/
│   ├── provided/                # Original synthetic DemoCity CSVs
│   └── generated/               # Generated additional synthetic city (SynthMetro)
├── scripts/
│   ├── generate_synthetic_data.py
│   └── seed_database.py
├── docs/                        # Detailed architecture, schema, API, ML, LP & testing docs
└── docker-compose.yml           # Optional PostgreSQL 17 container
```

## Dashboard Pages (11)

1. **Overview** — KPI summary cards, 30-day consumption trend, zone averages, priority table
2. **City Management** — Register, label (Synthetic vs Real), switch, and delete cities
3. **Zone Management** — Register zones, customize priority levels (1–5) & minimum essential ratios
4. **Dataset Upload** — Preview, validate, and store Zones & Historical Consumption CSVs in PostgreSQL
5. **Historical Analysis** — Zone/city water consumption, temperature, and rainfall charts
6. **Model Training** — Chronological Train/Val/Test training for Baseline, Random Forest, and XGBoost
7. **Demand Forecasting** — Next-day and recursive 7-day forecasts with explicit weather inputs/assumptions
8. **Optimal Water Allocation** — SciPy LP optimization, shortage alerts, proportional comparison charts
9. **Scenario Simulation** — Normal (100%), 10%, 25%, 50%, and custom shortage simulations
10. **Model Performance** — MAE, RMSE, R² comparison, Actual-vs-Predicted test curves, feature importances
11. **Reports** — One-click CSV downloads (forecasts, allocations, model metrics, scenario comparisons)

## Setup & Installation

### 1. Database Setup (PostgreSQL 17)

**Option A — Local PostgreSQL 17:**
Create the database in `psql`:
```sql
CREATE DATABASE water_allocation_db;
```
**Option B — Docker Compose:**
```bash
docker compose up -d
```

Configure `backend/.env` (copy from `backend/.env.example`) with your PostgreSQL credentials:
```env
DATABASE_URL=postgresql+psycopg2://postgres:YOUR_PASSWORD@localhost:5432/water_allocation_db
```

### 2. Backend Setup

```bash
cd backend
pip install -r requirements.txt
```

### 3. Seed Sample Synthetic Data (Optional)

```bash
python scripts/seed_database.py
```

To generate an additional synthetic city dataset:
```bash
python scripts/generate_synthetic_data.py --city "HarborView" --days 730 --seed 202 --climate temperate
```

### 4. Frontend Setup

```bash
cd frontend
npm install
```

## Running the Application

**Terminal 1 — Start FastAPI Backend:**
```bash
cd backend
python -m uvicorn app.main:app --reload --port 8000
```
API docs available at: `http://127.0.0.1:8000/docs`

**Terminal 2 — Start React Frontend:**
```bash
cd frontend
npm run dev
```
Open dashboard at: `http://localhost:5173`

## Running Automated Tests

```bash
python -m pytest backend/tests -v
```

## Additional Documentation

- [System Architecture](docs/ARCHITECTURE.md)
- [Database Schema](docs/DATABASE_SCHEMA.md)
- [API Documentation](docs/API_DOCUMENTATION.md)
- [Dataset Description](docs/DATASET_DESCRIPTION.md)
- [Machine Learning Methodology](docs/ML_METHODOLOGY.md)
- [Optimization Formulation](docs/OPTIMIZATION_FORMULATION.md)
- [Testing Documentation](docs/TESTING.md)
- [Limitations & Future Enhancements](docs/LIMITATIONS_AND_FUTURE_WORK.md)
