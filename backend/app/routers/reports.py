from fastapi import APIRouter, Depends, HTTPException, Query
from fastapi.responses import Response
from sqlalchemy.orm import Session

from app.database import get_db
from app.models import (
    AllocationResult,
    AllocationRun,
    City,
    Forecast,
    ModelEvaluation,
    SimulationScenario,
    Zone,
)
from app.services.reports import dicts_to_csv_bytes

router = APIRouter(prefix="/api/reports", tags=["Reports"])


def _csv_response(data: bytes, filename: str) -> Response:
    return Response(
        content=data,
        media_type="text/csv; charset=utf-8",
        headers={"Content-Disposition": f'attachment; filename="{filename}"'},
    )


@router.get("/forecast.csv")
def download_forecast_csv(city_id: int = Query(...), db: Session = Depends(get_db)):
    city = db.query(City).filter(City.id == city_id).first()
    if not city:
        raise HTTPException(status_code=404, detail="City not found.")
    rows = (
        db.query(Forecast, Zone.zone_code, Zone.zone_type, Zone.priority_level)
        .join(Zone, Forecast.zone_id == Zone.id)
        .filter(Forecast.city_id == city.id)
        .order_by(Forecast.created_at.desc(), Forecast.forecast_date.asc(), Zone.zone_code.asc())
        .all()
    )
    records = [
        {
            "city": city.name,
            "zone_code": r.zone_code,
            "zone_type": r.zone_type,
            "priority_level": r.priority_level,
            "forecast_date": r.Forecast.forecast_date.isoformat(),
            "horizon_days": r.Forecast.horizon_days,
            "predicted_liters": r.Forecast.predicted_liters,
            "model_name": r.Forecast.model_name,
            "assumed_temperature_c": r.Forecast.assumed_temperature_c,
            "assumed_rainfall_mm": r.Forecast.assumed_rainfall_mm,
            "weather_source": r.Forecast.weather_source,
            "created_at": r.Forecast.created_at.isoformat() if r.Forecast.created_at else "",
        }
        for r in rows
    ]
    fields = [
        "city",
        "zone_code",
        "zone_type",
        "priority_level",
        "forecast_date",
        "horizon_days",
        "predicted_liters",
        "model_name",
        "assumed_temperature_c",
        "assumed_rainfall_mm",
        "weather_source",
        "created_at",
    ]
    safe_name = city.name.lower().replace(" ", "_")
    return _csv_response(dicts_to_csv_bytes(records, fields), f"{safe_name}_demand_forecasts.csv")


@router.get("/allocation.csv")
def download_allocation_csv(
    city_id: int = Query(...),
    run_id: int | None = Query(default=None),
    db: Session = Depends(get_db),
):
    city = db.query(City).filter(City.id == city_id).first()
    if not city:
        raise HTTPException(status_code=404, detail="City not found.")

    q = db.query(AllocationRun).filter(AllocationRun.city_id == city.id)
    if run_id is not None:
        runs = q.filter(AllocationRun.id == run_id).all()
    else:
        runs = q.order_by(AllocationRun.created_at.desc()).all()

    records = []
    for run in runs:
        res_rows = (
            db.query(AllocationResult, Zone.zone_code, Zone.zone_type, Zone.population)
            .join(Zone, AllocationResult.zone_id == Zone.id)
            .filter(AllocationResult.run_id == run.id)
            .order_by(AllocationResult.priority_level.desc(), Zone.zone_code.asc())
            .all()
        )
        for r in res_rows:
            records.append(
                {
                    "run_id": run.id,
                    "city": city.name,
                    "label": run.label,
                    "total_available_supply": run.total_available_supply,
                    "solver_status": run.solver_status,
                    "min_requirements_feasible": run.min_requirements_feasible,
                    "improvement_percent": run.improvement_percent,
                    "zone_code": r.zone_code,
                    "zone_type": r.zone_type,
                    "population": r.population,
                    "priority_level": r.AllocationResult.priority_level,
                    "predicted_demand": r.AllocationResult.predicted_demand,
                    "min_essential_required": r.AllocationResult.min_essential_required,
                    "allocated_liters": r.AllocationResult.allocated_liters,
                    "unmet_demand": r.AllocationResult.unmet_demand,
                    "allocation_pct": r.AllocationResult.allocation_pct,
                    "proportional_allocated": r.AllocationResult.proportional_allocated,
                    "proportional_unmet": r.AllocationResult.proportional_unmet,
                    "proportional_pct": r.AllocationResult.proportional_pct,
                    "created_at": run.created_at.isoformat() if run.created_at else "",
                }
            )
    fields = [
        "run_id",
        "city",
        "label",
        "total_available_supply",
        "solver_status",
        "min_requirements_feasible",
        "improvement_percent",
        "zone_code",
        "zone_type",
        "population",
        "priority_level",
        "predicted_demand",
        "min_essential_required",
        "allocated_liters",
        "unmet_demand",
        "allocation_pct",
        "proportional_allocated",
        "proportional_unmet",
        "proportional_pct",
        "created_at",
    ]
    safe_name = city.name.lower().replace(" ", "_")
    return _csv_response(dicts_to_csv_bytes(records, fields), f"{safe_name}_allocation_results.csv")


@router.get("/model-performance.csv")
def download_model_performance_csv(city_id: int = Query(...), db: Session = Depends(get_db)):
    city = db.query(City).filter(City.id == city_id).first()
    if not city:
        raise HTTPException(status_code=404, detail="City not found.")
    evals = (
        db.query(ModelEvaluation)
        .filter(ModelEvaluation.city_id == city.id)
        .order_by(ModelEvaluation.created_at.desc(), ModelEvaluation.val_rmse.asc())
        .all()
    )
    records = [
        {
            "city": city.name,
            "training_run_id": e.training_run_id,
            "model_name": e.model_name,
            "is_selected": e.is_selected,
            "val_mae": e.val_mae,
            "val_rmse": e.val_rmse,
            "val_r2": e.val_r2,
            "test_mae": e.test_mae,
            "test_rmse": e.test_rmse,
            "test_r2": e.test_r2,
            "train_rows": e.train_rows,
            "val_rows": e.val_rows,
            "test_rows": e.test_rows,
            "train_date_range": e.train_date_range,
            "val_date_range": e.val_date_range,
            "test_date_range": e.test_date_range,
            "created_at": e.created_at.isoformat() if e.created_at else "",
        }
        for e in evals
    ]
    fields = [
        "city",
        "training_run_id",
        "model_name",
        "is_selected",
        "val_mae",
        "val_rmse",
        "val_r2",
        "test_mae",
        "test_rmse",
        "test_r2",
        "train_rows",
        "val_rows",
        "test_rows",
        "train_date_range",
        "val_date_range",
        "test_date_range",
        "created_at",
    ]
    safe_name = city.name.lower().replace(" ", "_")
    return _csv_response(dicts_to_csv_bytes(records, fields), f"{safe_name}_model_performance.csv")


@router.get("/scenarios.csv")
def download_scenarios_csv(city_id: int = Query(...), db: Session = Depends(get_db)):
    city = db.query(City).filter(City.id == city_id).first()
    if not city:
        raise HTTPException(status_code=404, detail="City not found.")
    sims = (
        db.query(SimulationScenario)
        .filter(SimulationScenario.city_id == city.id)
        .order_by(SimulationScenario.created_at.desc(), SimulationScenario.shortage_percent.asc())
        .all()
    )
    records = [
        {
            "city": city.name,
            "scenario_name": s.scenario_name,
            "scenario_type": s.scenario_type,
            "shortage_percent": s.shortage_percent,
            "baseline_supply": s.baseline_supply,
            "available_supply": s.available_supply,
            "total_demand": s.total_demand,
            "total_allocated": s.total_allocated,
            "total_unmet": s.total_unmet,
            "min_requirements_feasible": s.min_requirements_feasible,
            "weighted_unmet_optimized": s.weighted_unmet_optimized,
            "weighted_unmet_proportional": s.weighted_unmet_proportional,
            "improvement_percent": s.improvement_percent,
            "shortage_warning": s.shortage_warning or "",
            "created_at": s.created_at.isoformat() if s.created_at else "",
        }
        for s in sims
    ]
    fields = [
        "city",
        "scenario_name",
        "scenario_type",
        "shortage_percent",
        "baseline_supply",
        "available_supply",
        "total_demand",
        "total_allocated",
        "total_unmet",
        "min_requirements_feasible",
        "weighted_unmet_optimized",
        "weighted_unmet_proportional",
        "improvement_percent",
        "shortage_warning",
        "created_at",
    ]
    safe_name = city.name.lower().replace(" ", "_")
    return _csv_response(dicts_to_csv_bytes(records, fields), f"{safe_name}_scenario_comparison.csv")
