from datetime import date, timedelta

import numpy as np
import pandas as pd

from app.services.ml_pipeline import (
    engineer_features,
    forecast_zone_recursive,
    load_city_model,
    train_and_evaluate_city_models,
)


def _make_synthetic_df(days: int = 90) -> pd.DataFrame:
    rng = np.random.default_rng(7)
    start = date(2025, 1, 1)
    zones = [
        (1, "Z01", "Hospital", 900, 180000),
        (2, "Z02", "Residential", 5000, 600000),
        (3, "Z03", "School", 1500, 90000),
    ]
    rows = []
    for i in range(days):
        d = start + timedelta(days=i)
        temp = 24.0 + 4.0 * np.sin(2 * np.pi * i / 30.0) + rng.normal(0, 0.5)
        rain = 0.0 if i % 6 != 0 else 5.0
        for zid, zcode, ztype, pop, base in zones:
            wk = 0.7 if ztype == "School" and d.weekday() >= 5 else 1.0
            cons = base * wk * (1 + 0.01 * (temp - 24.0)) * (1 - 0.01 * rain) * rng.normal(1, 0.02)
            rows.append(
                {
                    "zone_id": zid,
                    "zone_code": zcode,
                    "zone_type": ztype,
                    "population": pop,
                    "date": d,
                    "consumption_liters": float(round(cons, 1)),
                    "temperature_c": float(round(temp, 1)),
                    "rainfall_mm": float(rain),
                }
            )
    return pd.DataFrame(rows)


def test_feature_engineering_prevents_leakage():
    df = _make_synthetic_df(30)
    feat = engineer_features(df)
    z1 = feat[feat["zone_id"] == 1].sort_values("date").reset_index(drop=True)
    raw_z1 = df[df["zone_id"] == 1].sort_values("date").reset_index(drop=True)

    # First kept row corresponds to index >= 3 in raw_z1 (min_periods=3 for 7d avg)
    first_date = z1.loc[0, "date"].date()
    raw_idx = raw_z1.index[raw_z1["date"] == first_date][0]
    assert z1.loc[0, "prev_day_consumption"] == raw_z1.loc[raw_idx - 1, "consumption_liters"]
    assert abs(
        z1.loc[0, "prev_7day_avg_consumption"]
        - raw_z1.loc[max(0, raw_idx - 7) : raw_idx - 1, "consumption_liters"].mean()
    ) < 1e-6


def test_chronological_split_training_and_recursive_forecast(temp_model_dir):
    df = _make_synthetic_df(100)
    res = train_and_evaluate_city_models(
        city_id=99,
        raw_df=df,
        train_ratio=0.70,
        val_ratio=0.15,
        model_dir=temp_model_dir,
    )
    assert len(res["evaluations"]) == 3
    selected = [e for e in res["evaluations"] if e["is_selected"]]
    assert len(selected) == 1

    # Confirm chronological non-overlap between train, val, and test date ranges
    tr_end = selected[0]["train_date_range"].split(" to ")[1]
    va_start, va_end = selected[0]["val_date_range"].split(" to ")
    te_start = selected[0]["test_date_range"].split(" to ")[0]
    assert tr_end < va_start
    assert va_end < te_start

    # Load saved model and generate 7-day forecast
    bundle, meta = load_city_model(99, model_dir=temp_model_dir)
    assert bundle["model_name"] == res["selected_model"]
    assert len(meta["actual_vs_predicted"]) > 0

    hist_z1 = (
        df[df["zone_id"] == 1][["date", "consumption_liters", "temperature_c", "rainfall_mm"]]
        .tail(14)
        .to_dict(orient="records")
    )
    preds = forecast_zone_recursive(
        bundle=bundle,
        zone_info={
            "id": 1,
            "zone_code": "Z01",
            "zone_type": "Hospital",
            "population": 900,
            "priority_level": 5,
        },
        recent_history=hist_z1,
        horizon_days=7,
        default_temp_c=26.5,
        default_rainfall_mm=0.0,
    )
    assert len(preds) == 7
    assert [p["horizon_days"] for p in preds] == [1, 2, 3, 4, 5, 6, 7]
    assert all(p["predicted_liters"] > 0 for p in preds)
    assert all(p["assumed_temperature_c"] == 26.5 for p in preds)
