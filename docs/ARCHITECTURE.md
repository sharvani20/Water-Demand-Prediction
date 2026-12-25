# System Architecture

## Overview

The **AI-Based Water Demand Prediction and Priority-Aware Optimal Water Allocation System** (`AquaOptima`) is a full-stack, multi-city decision-support web application built with:

- **Frontend:** React.js (Vite), plain CSS (blue & white water-themed responsive layout), Recharts for visualizations, Lucide icons.
- **Backend:** Python FastAPI with modular routers and service layers.
- **Database:** PostgreSQL 17 via SQLAlchemy ORM (normalized schema with foreign keys, unique constraints, and check constraints).
- **Machine Learning:** Scikit-learn (`RandomForestRegressor`), XGBoost (`XGBRegressor`), Pandas, NumPy, and Joblib artifact persistence.
- **Optimization:** SciPy Linear Programming (`scipy.optimize.linprog` using the HiGHS solver).

## High-Level Data Flow

```text
+---------------------------------------------------------------+
|                 React.js Frontend Dashboard                   |
|  11 Pages: Overview, Cities, Zones, Upload, History,          |
|  Training, Forecasting, Allocation, Simulation, Perf, Reports |
+----------------------------+----------------------------------+
                             | REST / JSON + CSV Multipart
                             v
+---------------------------------------------------------------+
|                    FastAPI Backend Server                      |
|  Routers: overview | cities | zones | datasets | models |     |
|           forecasts | allocations | simulations | reports      |
+----+------------------+--------------------+------------------+
     |                  |                    |
     v                  v                    v
+------------+   +--------------+    +-------------------+
| CSV        |   | ML Pipeline  |    | SciPy LP          |
| Validator  |   | RF / XGBoost |    | Optimizer (HiGHS) |
| (Pandas)   |   | Baseline     |    | + Fallback        |
+-----+------+   +------+-------+    +---------+---------+
      |                 |                      |
      v                 v                      v
+---------------------------------------------------------------+
|                  PostgreSQL Database                           |
|  cities | zones | historical_consumption | model_evaluations  |
|  forecasts | allocation_runs | allocation_results |           |
|  simulation_scenarios                                         |
+---------------------------------------------------------------+
                        |
                        v
            +-----------------------+
            | Saved Model Artifacts |
            | backend/saved_models/ |
            | (.joblib + .json)     |
            +-----------------------+
```

## Multi-City Design

No city name, zone layout, population, or consumption value is hardcoded anywhere in the application:
- Administrators register any number of cities via the UI or CSV upload.
- Models are trained and saved **per city** (`city_{city_id}_best_model.joblib`).
- The top bar city selector scopes every dashboard chart, forecast, allocation, simulation, and CSV export to the selected city.
