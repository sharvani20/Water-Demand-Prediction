# Machine Learning Methodology

## Problem Framing

Given historical daily water consumption, weather observations, calendar context, and zone metadata for a single city, predict the next day's water consumption $y_{z,t}$ (liters) for zone $z$ on date $t$.

## Engineered Features (Strictly Leakage-Free)

| Feature | Type | Source |
|---|---|---|
| `month` | Calendar | `date.month` (1–12) |
| `day_of_week` | Calendar | `date.dayofweek` (0=Mon..6=Sun) |
| `is_weekend` | Calendar | `1` if Sat/Sun else `0` |
| `temperature_c` | Weather | Observed historically; user-supplied or explicitly assumed average for future |
| `rainfall_mm` | Weather | Observed historically; user-supplied or explicitly assumed average for future |
| `population` | Zone metadata | Static per zone |
| `zone_type_*` | Zone metadata | One-hot encoded category (`Hospital`, `School`, `Residential`, `Commercial`, `Industrial`) |
| `prev_day_consumption` | Lag | `consumption_liters` shifted by **1 day** inside each zone |
| `prev_7day_avg_consumption` | Lag | Rolling mean of the previous 7 days, **shifted by 1 day** so target day $t$ is never included |

## Chronological Splitting (No Random Shuffling)

Data is partitioned strictly by unique ordered dates:
- **Training set** (default 70%): earliest dates.
- **Validation set** (default 15%): middle dates (used for model selection).
- **Test set** (default 15%): latest dates (held out solely for unbiased evaluation and Actual-vs-Predicted charts).

All zones on a given date are placed into the same split to prevent cross-zone temporal leakage.

## Models Compared

1. **Baseline (`Baseline (7-Day Avg)`):** Predicts `prev_7day_avg_consumption`.
2. **Random Forest (`RandomForestRegressor`):** 200 trees, `max_depth=14`, `min_samples_leaf=2`, `random_state=42`.
3. **XGBoost (`XGBRegressor`):** 250 trees, `max_depth=6`, `learning_rate=0.05`, `subsample=0.85`, `colsample_bytree=0.85`, `random_state=42`.

## Evaluation & Auto-Selection

All three models are evaluated using **MAE**, **RMSE**, and **$R^2$** on both Validation and Test splits. The model with the **lowest Validation RMSE** (tie-broken by Validation MAE) is automatically selected, saved with `joblib`, and used for forecasting.

## Recursive Multi-Day Forecasting

For a 7-day forecast ($h = 1 \dots 7$):
- Step $h=1$ uses the latest actual historical observations for lags.
- Steps $h=2 \dots 7$ update the lag buffer using **only the model's own previously predicted values** — future actual consumption is never accessed.
