# Testing Documentation

Automated unit and integration tests live in `backend/tests/` and run via `pytest`.

## Running Tests

```bash
python -m pytest backend/tests -v
```

## Test Coverage Matrix

| File | Scenario Tested | Verification |
|---|---|---|
| `test_csv_validation.py` | Provided `zones.csv` & `water_consumption.csv` | Valid schema, exact row counts (5 / 5,480), 0 errors, 0 duplicates |
| `test_csv_validation.py` | Missing required columns | Rejected with `missing_columns` reported |
| `test_csv_validation.py` | Missing values, bad dates, negative consumption | Row/column issues flagged; only valid rows returned |
| `test_csv_validation.py` | Duplicate `(city, zone_id, date)` & `(city, zone_id)` | Caught as warnings and excluded from insert list |
| `test_ml_pipeline.py` | Leakage-free feature engineering | Lagged features strictly reference past dates ($t-1$ and $t-7\dots t-1$) |
| `test_ml_pipeline.py` | Chronological Train/Val/Test split | Zero date overlap, ordered train < val < test |
| `test_ml_pipeline.py` | Save/load & 7-day recursive forecasting | Positive forecasts, exact horizon steps, respects weather assumptions |
| `test_optimizer.py` | Sufficient supply | 100% allocation, 0 unmet, remaining supply calculated |
| `test_optimizer.py` | Feasible shortage | Constraints hold (`min <= x <= demand`, `sum <= S`), beats proportional |
| `test_optimizer.py` | Insufficient supply for minimums | Explicit `SHORTAGE WARNING`, `min_requirements_feasible=False`, priority-tier fallback |
| `test_optimizer.py` | Zero water supply | All allocations 0, explicit `CRITICAL SHORTAGE` warning |
| `test_optimizer.py` | Priority modification | Swapping Hospital/Industrial priorities alters LP allocation as expected |
| `test_api_integration.py` | End-to-end multi-city workflow | Upload 2 cities, update priority, train, forecast 1d & 7d, optimize, simulate, overview, all 4 CSV downloads |
