# Limitations and Future Enhancements

## Current Limitations

1. **Synthetic Data Only:** The included datasets (`DemoCity` and `SynthMetro`) are synthetic demonstration datasets. Reported model metrics (MAE, RMSE, $R^2$) reflect performance on simulated patterns and **cannot be claimed as real-world municipal forecasting accuracy** without validation against actual utility meter data.
2. **Weather Forecast Integration:** Future predictions rely on user-provided weather forecast values or recent 7-day historical average weather assumptions rather than live meteorological APIs.
3. **No Network Hydraulics:** The LP optimizer models water supply balance at the zone level and does not simulate pipe pressure, pump energy limits, valve scheduling, leakage/non-revenue water losses, or reservoir storage dynamics.
4. **No Authentication / RBAC:** Designed as an academic prototype without login/role-based access control.
5. **Single-Step Global Priority Weights:** Uses quadratic weights $w_i = p_i^2$; municipal policy frameworks may require equity floors, time-of-day tariffs, or multi-objective fairness constraints.

## Future Enhancements

- Integrate real-time weather forecast APIs (e.g., Open-Meteo / IMD) for automated 7-day forecasts.
- Add **Authentication & Role-Based Access Control** (Admin vs Operator vs Public Viewer).
- Incorporate **fairness / equity constraints** (e.g., max-min allocation or piecewise-linear shortage penalties) and multi-day reservoir storage optimization.
- Add **anomaly / leak detection** comparing predicted demand against actual SCADA meter readings.
- Expand modeling with **SARIMA / Prophet / LSTM** ensembles and **hyperparameter tuning** using `TimeSeriesSplit`.
- Provide **PDF report generation** with embedded charts alongside CSV exports.
- Containerize backend + frontend + PostgreSQL with full Docker Compose deployment and CI/CD pipelines.
