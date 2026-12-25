# Database Schema (PostgreSQL)

All tables are defined in `backend/app/models.py` and created automatically on startup (`AUTO_CREATE_TABLES=true`) or via `scripts/seed_database.py`.

## Entity Relationship Summary

```text
cities (1) ──< (N) zones
cities (1) ──< (N) historical_consumption >── (1) zones
cities (1) ──< (N) model_evaluations
cities (1) ──< (N) forecasts >── (1) zones
cities (1) ──< (N) allocation_runs (1) ──< (N) allocation_results >── (1) zones
cities (1) ──< (N) simulation_scenarios
```

## Tables

1. **`cities`**: `id`, `name` (UNIQUE), `region`, `country`, `description`, `is_synthetic` (BOOLEAN), `created_at`.
2. **`zones`**: `id`, `city_id` (FK → `cities.id`), `zone_code`, `zone_name`, `zone_type`, `population` (CHECK ≥ 0), `priority_level` (CHECK 1–5), `min_essential_ratio` (CHECK 0–1), `min_essential_liters`, `created_at`, `updated_at`.
   - Unique constraint: `(city_id, zone_code)`.
3. **`historical_consumption`**: `id`, `city_id` (FK), `zone_id` (FK), `date`, `consumption_liters` (CHECK ≥ 0), `temperature_c`, `rainfall_mm` (CHECK ≥ 0), `is_synthetic`, `created_at`.
   - Unique constraint: `(city_id, zone_id, date)`.
   - Indexes: `(city_id, date)`, `(zone_id, date)`.
4. **`model_evaluations`**: `id`, `city_id` (FK), `training_run_id`, `model_name`, `val_mae`, `val_rmse`, `val_r2`, `test_mae`, `test_rmse`, `test_r2`, `train_rows`, `val_rows`, `test_rows`, `train_date_range`, `val_date_range`, `test_date_range`, `is_selected`, `artifact_path`, `feature_importance` (JSON), `created_at`.
5. **`forecasts`**: `id`, `city_id` (FK), `zone_id` (FK), `forecast_date`, `horizon_days`, `predicted_liters`, `model_name`, `assumed_temperature_c`, `assumed_rainfall_mm`, `weather_source`, `created_at`.
6. **`allocation_runs`**: `id`, `city_id` (FK), `label`, `target_date`, `total_available_supply`, `total_predicted_demand`, `total_allocated`, `total_unmet_demand`, `remaining_supply`, `min_requirements_feasible`, `solver_status`, `shortage_warning`, `weighted_unmet_optimized`, `weighted_unmet_proportional`, `improvement_percent`, `created_at`.
7. **`allocation_results`**: `id`, `run_id` (FK → `allocation_runs.id`), `zone_id` (FK), `priority_level`, `predicted_demand`, `min_essential_required`, `allocated_liters`, `unmet_demand`, `allocation_pct`, `proportional_allocated`, `proportional_unmet`, `proportional_pct`.
8. **`simulation_scenarios`**: `id`, `city_id` (FK), `scenario_name`, `scenario_type`, `shortage_percent`, `baseline_supply`, `available_supply`, `total_demand`, `total_allocated`, `total_unmet`, `min_requirements_feasible`, `shortage_warning`, `weighted_unmet_optimized`, `weighted_unmet_proportional`, `improvement_percent`, `zone_breakdown` (JSON), `created_at`.

All foreign keys use `ON DELETE CASCADE` for clean city/zone lifecycle management.
