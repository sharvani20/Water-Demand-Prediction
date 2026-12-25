import json
import uuid
from datetime import date, timedelta
from pathlib import Path
from typing import Any

import joblib
import numpy as np
import pandas as pd
from sklearn.ensemble import RandomForestRegressor
from sklearn.metrics import mean_absolute_error, mean_squared_error, r2_score
from xgboost import XGBRegressor

from app.config import settings

NUMERIC_FEATURES = [
    "month",
    "day_of_week",
    "is_weekend",
    "temperature_c",
    "rainfall_mm",
    "population",
    "prev_day_consumption",
    "prev_7day_avg_consumption",
]


def _city_artifact_paths(city_id: int, model_dir: Path | None = None) -> tuple[Path, Path]:
    base = model_dir or settings.model_dir_path
    base.mkdir(parents=True, exist_ok=True)
    return base / f"city_{city_id}_best_model.joblib", base / f"city_{city_id}_metadata.json"


def _compute_metrics(y_true: np.ndarray, y_pred: np.ndarray) -> dict[str, float]:
    mae = float(mean_absolute_error(y_true, y_pred))
    rmse = float(np.sqrt(mean_squared_error(y_true, y_pred)))
    r2 = float(r2_score(y_true, y_pred)) if len(y_true) > 1 and np.var(y_true) > 0 else 0.0
    return {
        "mae": round(mae, 2),
        "rmse": round(rmse, 2),
        "r2": round(r2, 4),
    }


def engineer_features(raw_df: pd.DataFrame) -> pd.DataFrame:
    """
    Build strictly leakage-free supervised learning features.

    Expected columns:
        zone_id, zone_code, zone_type, population, date,
        consumption_liters, temperature_c, rainfall_mm
    """
    if raw_df.empty:
        raise ValueError("No historical consumption data available for feature engineering.")

    df = raw_df.copy()
    df["date"] = pd.to_datetime(df["date"])
    df = df.sort_values(["zone_id", "date"]).reset_index(drop=True)

    # Calendar features (known at prediction time)
    df["month"] = df["date"].dt.month
    df["day_of_week"] = df["date"].dt.day_of_week
    df["is_weekend"] = (df["day_of_week"] >= 5).astype(int)

    # Strictly lagged consumption features (shifted by 1 day inside each zone -> NO leakage)
    grouped = df.groupby("zone_id")["consumption_liters"]
    df["prev_day_consumption"] = grouped.shift(1)
    df["prev_7day_avg_consumption"] = grouped.transform(
        lambda s: s.shift(1).rolling(window=7, min_periods=3).mean()
    )

    # Drop rows without enough lag history
    df = df.dropna(subset=["prev_day_consumption", "prev_7day_avg_consumption"]).reset_index(
        drop=True
    )
    return df


def _encode_features(
    df: pd.DataFrame, feature_columns: list[str] | None = None
) -> tuple[pd.DataFrame, list[str]]:
    base = df[NUMERIC_FEATURES + ["zone_type"]].copy()
    encoded = pd.get_dummies(base, columns=["zone_type"], prefix="zt", dtype=float)
    if feature_columns is None:
        cols = sorted(encoded.columns.tolist())
        return encoded[cols], cols
    for c in feature_columns:
        if c not in encoded.columns:
            encoded[c] = 0.0
    return encoded[feature_columns], feature_columns


def _extract_feature_importance(model: Any, feature_columns: list[str]) -> dict[str, float]:
    if not hasattr(model, "feature_importances_"):
        return {}
    importances = model.feature_importances_
    pairs = {
        col: round(float(val), 4)
        for col, val in zip(feature_columns, importances)
    }
    return dict(sorted(pairs.items(), key=lambda kv: kv[1], reverse=True))


def train_and_evaluate_city_models(
    city_id: int,
    raw_df: pd.DataFrame,
    train_ratio: float = 0.70,
    val_ratio: float = 0.15,
    model_dir: Path | None = None,
) -> dict[str, Any]:
    """
    Train Baseline, Random Forest, and XGBoost on chronologically split city data.
    Automatically selects the best model by Validation RMSE and persists artifact + metadata.
    """
    feat_df = engineer_features(raw_df)
    unique_dates = sorted(feat_df["date"].unique())
    if len(unique_dates) < 30:
        raise ValueError(
            f"Need at least 30 unique historical dates after lag generation to train reliably "
            f"(found {len(unique_dates)})."
        )

    n_dates = len(unique_dates)
    train_end_idx = int(n_dates * train_ratio)
    val_end_idx = int(n_dates * (train_ratio + val_ratio))

    # Ensure every split has at least 5 dates
    train_end_idx = max(10, min(train_end_idx, n_dates - 10))
    val_end_idx = max(train_end_idx + 5, min(val_end_idx, n_dates - 5))

    train_dates = set(unique_dates[:train_end_idx])
    val_dates = set(unique_dates[train_end_idx:val_end_idx])
    test_dates = set(unique_dates[val_end_idx:])

    train_df = feat_df[feat_df["date"].isin(train_dates)].copy()
    val_df = feat_df[feat_df["date"].isin(val_dates)].copy()
    test_df = feat_df[feat_df["date"].isin(test_dates)].copy()

    X_train, feature_columns = _encode_features(train_df)
    X_val, _ = _encode_features(val_df, feature_columns)
    X_test, _ = _encode_features(test_df, feature_columns)

    y_train = train_df["consumption_liters"].to_numpy(dtype=float)
    y_val = val_df["consumption_liters"].to_numpy(dtype=float)
    y_test = test_df["consumption_liters"].to_numpy(dtype=float)

    train_range = f"{train_df['date'].min().date()} to {train_df['date'].max().date()}"
    val_range = f"{val_df['date'].min().date()} to {val_df['date'].max().date()}"
    test_range = f"{test_df['date'].min().date()} to {test_df['date'].max().date()}"

    run_id = uuid.uuid4().hex[:12]

    # 1. Baseline: Previous 7-day moving average
    val_pred_base = val_df["prev_7day_avg_consumption"].to_numpy(dtype=float)
    test_pred_base = test_df["prev_7day_avg_consumption"].to_numpy(dtype=float)

    candidates: list[dict[str, Any]] = [
        {
            "model_name": "Baseline (7-Day Avg)",
            "model_obj": None,
            "val_metrics": _compute_metrics(y_val, val_pred_base),
            "test_metrics": _compute_metrics(y_test, test_pred_base),
            "test_preds": test_pred_base,
            "feature_importance": {"prev_7day_avg_consumption": 1.0},
        }
    ]

    # 2. Random Forest Regressor
    rf = RandomForestRegressor(
        n_estimators=200,
        max_depth=14,
        min_samples_leaf=2,
        random_state=42,
        n_jobs=-1,
    )
    rf.fit(X_train, y_train)
    val_pred_rf = np.clip(rf.predict(X_val), 0, None)
    test_pred_rf = np.clip(rf.predict(X_test), 0, None)
    candidates.append(
        {
            "model_name": "Random Forest",
            "model_obj": rf,
            "val_metrics": _compute_metrics(y_val, val_pred_rf),
            "test_metrics": _compute_metrics(y_test, test_pred_rf),
            "test_preds": test_pred_rf,
            "feature_importance": _extract_feature_importance(rf, feature_columns),
        }
    )

    # 3. XGBoost Regressor
    xgb = XGBRegressor(
        n_estimators=250,
        max_depth=6,
        learning_rate=0.05,
        subsample=0.85,
        colsample_bytree=0.85,
        random_state=42,
        n_jobs=-1,
        objective="reg:squarederror",
    )
    xgb.fit(
        X_train,
        y_train,
        eval_set=[(X_val, y_val)],
        verbose=False,
    )
    val_pred_xgb = np.clip(xgb.predict(X_val), 0, None)
    test_pred_xgb = np.clip(xgb.predict(X_test), 0, None)
    candidates.append(
        {
            "model_name": "XGBoost",
            "model_obj": xgb,
            "val_metrics": _compute_metrics(y_val, val_pred_xgb),
            "test_metrics": _compute_metrics(y_test, test_pred_xgb),
            "test_preds": test_pred_xgb,
            "feature_importance": _extract_feature_importance(xgb, feature_columns),
        }
    )

    # Select best model strictly by validation RMSE (tie-break by validation MAE)
    best = min(
        candidates,
        key=lambda c: (c["val_metrics"]["rmse"], c["val_metrics"]["mae"]),
    )
    best_name = best["model_name"]

    model_path, meta_path = _city_artifact_paths(city_id, model_dir)
    bundle = {
        "city_id": city_id,
        "training_run_id": run_id,
        "model_name": best_name,
        "model_obj": best["model_obj"],
        "feature_columns": feature_columns,
        "all_models": {
            c["model_name"]: c["model_obj"]
            for c in candidates
            if c["model_obj"] is not None
        },
    }
    joblib.dump(bundle, model_path)

    # Save actual vs predicted points on the held-out test set for chart inspection
    avp_records: list[dict[str, Any]] = []
    test_reset = test_df.reset_index(drop=True)
    for i in range(len(test_reset)):
        avp_records.append(
            {
                "date": test_reset.loc[i, "date"].strftime("%Y-%m-%d"),
                "zone_id": int(test_reset.loc[i, "zone_id"]),
                "zone_code": str(test_reset.loc[i, "zone_code"]),
                "actual": round(float(y_test[i]), 1),
                "predicted": round(float(best["test_preds"][i]), 1),
                "baseline_predicted": round(float(test_pred_base[i]), 1),
                "rf_predicted": round(float(test_pred_rf[i]), 1),
                "xgb_predicted": round(float(test_pred_xgb[i]), 1),
            }
        )

    metadata = {
        "city_id": city_id,
        "training_run_id": run_id,
        "selected_model": best_name,
        "feature_columns": feature_columns,
        "train_rows": int(len(train_df)),
        "val_rows": int(len(val_df)),
        "test_rows": int(len(test_df)),
        "train_date_range": train_range,
        "val_date_range": val_range,
        "test_date_range": test_range,
        "actual_vs_predicted": avp_records,
    }
    meta_path.write_text(json.dumps(metadata), encoding="utf-8")

    evaluations = []
    for c in candidates:
        evaluations.append(
            {
                "city_id": city_id,
                "training_run_id": run_id,
                "model_name": c["model_name"],
                "val_mae": c["val_metrics"]["mae"],
                "val_rmse": c["val_metrics"]["rmse"],
                "val_r2": c["val_metrics"]["r2"],
                "test_mae": c["test_metrics"]["mae"],
                "test_rmse": c["test_metrics"]["rmse"],
                "test_r2": c["test_metrics"]["r2"],
                "train_rows": int(len(train_df)),
                "val_rows": int(len(val_df)),
                "test_rows": int(len(test_df)),
                "train_date_range": train_range,
                "val_date_range": val_range,
                "test_date_range": test_range,
                "is_selected": c["model_name"] == best_name,
                "artifact_path": str(model_path),
                "feature_importance": c["feature_importance"],
            }
        )

    return {
        "training_run_id": run_id,
        "selected_model": best_name,
        "evaluations": evaluations,
        "metadata": metadata,
    }


def load_city_model(
    city_id: int, model_dir: Path | None = None
) -> tuple[dict[str, Any], dict[str, Any]]:
    model_path, meta_path = _city_artifact_paths(city_id, model_dir)
    if not model_path.exists() or not meta_path.exists():
        raise FileNotFoundError(
            f"No trained model found for city ID {city_id}. Please train models first."
        )
    bundle = joblib.load(model_path)
    metadata = json.loads(meta_path.read_text(encoding="utf-8"))
    return bundle, metadata


def forecast_zone_recursive(
    bundle: dict[str, Any],
    zone_info: dict[str, Any],
    recent_history: list[dict[str, Any]],
    horizon_days: int = 1,
    daily_weather: list[dict[str, Any]] | None = None,
    default_temp_c: float | None = None,
    default_rainfall_mm: float | None = None,
    weather_note: str | None = None,
) -> list[dict[str, Any]]:
    """
    Generate 1-day or multi-day forecasts recursively for a single zone.
    Strictly uses past actual consumption for initial lags and feeds ONLY its own
    predicted values forward for multi-day horizons (never future actuals).
    """
    if not recent_history:
        raise ValueError(
            f"Zone {zone_info['zone_code']} has no historical consumption records to forecast from."
        )

    hist_sorted = sorted(recent_history, key=lambda r: r["date"])
    last_date: date = hist_sorted[-1]["date"]
    consumption_buffer = [float(r["consumption_liters"]) for r in hist_sorted[-14:]]

    # Compute transparent recent weather baseline for fallback assumptions
    recent_window = hist_sorted[-7:]
    hist_avg_temp = float(np.mean([float(r["temperature_c"]) for r in recent_window]))
    hist_avg_rain = float(np.mean([float(r["rainfall_mm"]) for r in recent_window]))

    feature_columns: list[str] = bundle["feature_columns"]
    model_name: str = bundle["model_name"]
    model_obj = bundle["model_obj"]

    forecasts: list[dict[str, Any]] = []
    for step in range(1, horizon_days + 1):
        target_date = last_date + timedelta(days=step)
        if daily_weather and len(daily_weather) >= step:
            w = daily_weather[step - 1]
            temp = float(w["temperature_c"])
            rain = float(w["rainfall_mm"])
            source = weather_note or "User-provided weather forecast"
        elif default_temp_c is not None or default_rainfall_mm is not None:
            temp = float(default_temp_c) if default_temp_c is not None else round(hist_avg_temp, 1)
            rain = float(default_rainfall_mm) if default_rainfall_mm is not None else round(hist_avg_rain, 1)
            source = weather_note or "User-provided weather assumption"
        else:
            temp = round(hist_avg_temp, 1)
            rain = round(hist_avg_rain, 1)
            source = weather_note or "Assumed 7-day recent historical average weather"

        prev_day = consumption_buffer[-1]
        prev_7 = float(np.mean(consumption_buffer[-7:]))

        if model_obj is None:
            pred = max(0.0, prev_7)
        else:
            row_df = pd.DataFrame(
                [
                    {
                        "month": target_date.month,
                        "day_of_week": target_date.weekday(),
                        "is_weekend": int(target_date.weekday() >= 5),
                        "temperature_c": temp,
                        "rainfall_mm": rain,
                        "population": int(zone_info["population"]),
                        "zone_type": str(zone_info["zone_type"]),
                        "prev_day_consumption": prev_day,
                        "prev_7day_avg_consumption": prev_7,
                    }
                ]
            )
            X_row, _ = _encode_features(row_df, feature_columns)
            pred = float(np.clip(model_obj.predict(X_row)[0], 0.0, None))

        consumption_buffer.append(pred)
        forecasts.append(
            {
                "zone_id": int(zone_info["id"]),
                "zone_code": zone_info["zone_code"],
                "zone_type": zone_info["zone_type"],
                "priority_level": int(zone_info["priority_level"]),
                "forecast_date": target_date,
                "horizon_days": step,
                "predicted_liters": round(pred, 2),
                "model_name": model_name,
                "assumed_temperature_c": round(temp, 2),
                "assumed_rainfall_mm": round(rain, 2),
                "weather_source": source,
            }
        )

    return forecasts
