import pandas as pd
from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy.orm import Session

from app.database import get_db
from app.models import City, HistoricalConsumption, ModelEvaluation, Zone
from app.schemas import ModelEvaluationRead, TrainRequest
from app.services.ml_pipeline import load_city_model, train_and_evaluate_city_models

router = APIRouter(prefix="/api/models", tags=["Models"])


@router.post("/train")
def train_models(payload: TrainRequest, db: Session = Depends(get_db)):
    city = db.query(City).filter(City.id == payload.city_id).first()
    if not city:
        raise HTTPException(status_code=404, detail="City not found.")

    rows = (
        db.query(
            HistoricalConsumption.zone_id,
            Zone.zone_code,
            Zone.zone_type,
            Zone.population,
            HistoricalConsumption.date,
            HistoricalConsumption.consumption_liters,
            HistoricalConsumption.temperature_c,
            HistoricalConsumption.rainfall_mm,
        )
        .join(Zone, HistoricalConsumption.zone_id == Zone.id)
        .filter(HistoricalConsumption.city_id == city.id)
        .all()
    )
    if not rows:
        raise HTTPException(
            status_code=400,
            detail=f"City '{city.name}' has no historical consumption data to train on.",
        )

    raw_df = pd.DataFrame(
        [
            {
                "zone_id": r.zone_id,
                "zone_code": r.zone_code,
                "zone_type": r.zone_type,
                "population": r.population,
                "date": r.date,
                "consumption_liters": r.consumption_liters,
                "temperature_c": r.temperature_c,
                "rainfall_mm": r.rainfall_mm,
            }
            for r in rows
        ]
    )

    try:
        result = train_and_evaluate_city_models(
            city_id=city.id,
            raw_df=raw_df,
            train_ratio=payload.train_ratio,
            val_ratio=payload.val_ratio,
        )
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc

    saved = []
    for ev in result["evaluations"]:
        row = ModelEvaluation(**ev)
        db.add(row)
        saved.append(row)
    db.commit()
    for s in saved:
        db.refresh(s)

    return {
        "city_id": city.id,
        "city_name": city.name,
        "training_run_id": result["training_run_id"],
        "selected_model": result["selected_model"],
        "evaluations": [ModelEvaluationRead.model_validate(s).model_dump() for s in saved],
    }


@router.get("/evaluations", response_model=list[ModelEvaluationRead])
def list_evaluations(city_id: int = Query(...), db: Session = Depends(get_db)):
    return (
        db.query(ModelEvaluation)
        .filter(ModelEvaluation.city_id == city_id)
        .order_by(ModelEvaluation.created_at.desc(), ModelEvaluation.val_rmse.asc())
        .all()
    )


@router.get("/actual-vs-predicted")
def get_actual_vs_predicted(
    city_id: int = Query(...),
    zone_id: int | None = Query(default=None),
    limit: int = Query(default=120, ge=1, le=1000),
    db: Session = Depends(get_db),
):
    city = db.query(City).filter(City.id == city_id).first()
    if not city:
        raise HTTPException(status_code=404, detail="City not found.")
    try:
        _, metadata = load_city_model(city_id)
    except FileNotFoundError as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc

    points = metadata.get("actual_vs_predicted", [])
    if zone_id is not None:
        points = [p for p in points if int(p["zone_id"]) == zone_id]
    else:
        # Aggregate per date across all zones when viewing whole city
        by_date: dict[str, dict] = {}
        for p in points:
            d = p["date"]
            if d not in by_date:
                by_date[d] = {
                    "date": d,
                    "zone_code": "ALL",
                    "actual": 0.0,
                    "predicted": 0.0,
                    "baseline_predicted": 0.0,
                    "rf_predicted": 0.0,
                    "xgb_predicted": 0.0,
                }
            by_date[d]["actual"] += p["actual"]
            by_date[d]["predicted"] += p["predicted"]
            by_date[d]["baseline_predicted"] += p["baseline_predicted"]
            by_date[d]["rf_predicted"] += p["rf_predicted"]
            by_date[d]["xgb_predicted"] += p["xgb_predicted"]
        points = [
            {
                **v,
                "actual": round(v["actual"], 1),
                "predicted": round(v["predicted"], 1),
                "baseline_predicted": round(v["baseline_predicted"], 1),
                "rf_predicted": round(v["rf_predicted"], 1),
                "xgb_predicted": round(v["xgb_predicted"], 1),
            }
            for _, v in sorted(by_date.items())
        ]

    points = points[-limit:]
    return {
        "city_id": city_id,
        "selected_model": metadata.get("selected_model"),
        "training_run_id": metadata.get("training_run_id"),
        "test_date_range": metadata.get("test_date_range"),
        "points": points,
    }
