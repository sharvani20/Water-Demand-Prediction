from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy import func
from sqlalchemy.orm import Session

from app.database import get_db
from app.models import (
    AllocationRun,
    City,
    Forecast,
    HistoricalConsumption,
    ModelEvaluation,
    SimulationScenario,
    Zone,
)

router = APIRouter(prefix="/api/overview", tags=["Overview"])


@router.get("")
def get_overview(city_id: int | None = Query(default=None), db: Session = Depends(get_db)):
    cities_count = db.query(func.count(City.id)).scalar() or 0

    city = None
    if city_id is not None:
        city = db.query(City).filter(City.id == city_id).first()
        if not city:
            raise HTTPException(status_code=404, detail="City not found.")
    else:
        city = db.query(City).order_by(City.id.asc()).first()

    if city is None:
        return {
            "cities_count": 0,
            "active_city": None,
            "zones_count": 0,
            "total_population": 0,
            "consumption_records": 0,
            "date_range": None,
            "avg_daily_city_demand": 0.0,
            "latest_model": None,
            "latest_forecast_total": 0.0,
            "latest_forecast_date": None,
            "latest_allocation": None,
            "simulations_count": 0,
            "recent_trend": [],
            "zone_breakdown": [],
        }

    zones = db.query(Zone).filter(Zone.city_id == city.id).order_by(Zone.priority_level.desc(), Zone.zone_code.asc()).all()
    total_pop = sum(z.population for z in zones)

    hist_stats = (
        db.query(
            func.count(HistoricalConsumption.id),
            func.min(HistoricalConsumption.date),
            func.max(HistoricalConsumption.date),
        )
        .filter(HistoricalConsumption.city_id == city.id)
        .first()
    )
    record_count = int(hist_stats[0] or 0)
    min_date, max_date = hist_stats[1], hist_stats[2]
    date_range = f"{min_date} to {max_date}" if min_date and max_date else None

    daily_totals = (
        db.query(
            HistoricalConsumption.date,
            func.sum(HistoricalConsumption.consumption_liters).label("total_liters"),
            func.avg(HistoricalConsumption.temperature_c).label("avg_temp"),
            func.avg(HistoricalConsumption.rainfall_mm).label("avg_rain"),
        )
        .filter(HistoricalConsumption.city_id == city.id)
        .group_by(HistoricalConsumption.date)
        .order_by(HistoricalConsumption.date.desc())
        .limit(30)
        .all()
    )
    daily_totals_asc = list(reversed(daily_totals))
    avg_daily_city_demand = (
        round(sum(float(r.total_liters) for r in daily_totals_asc) / len(daily_totals_asc), 2)
        if daily_totals_asc
        else 0.0
    )

    recent_trend = [
        {
            "date": r.date.isoformat(),
            "consumption_liters": round(float(r.total_liters), 1),
            "temperature_c": round(float(r.avg_temp), 1),
            "rainfall_mm": round(float(r.avg_rain), 1),
        }
        for r in daily_totals_asc
    ]

    # Per-zone average consumption over recent records
    zone_avgs = dict(
        db.query(
            HistoricalConsumption.zone_id,
            func.avg(HistoricalConsumption.consumption_liters),
        )
        .filter(HistoricalConsumption.city_id == city.id)
        .group_by(HistoricalConsumption.zone_id)
        .all()
    )
    zone_breakdown = [
        {
            "zone_id": z.id,
            "zone_code": z.zone_code,
            "zone_type": z.zone_type,
            "priority_level": z.priority_level,
            "population": z.population,
            "avg_consumption": round(float(zone_avgs.get(z.id, 0.0) or 0.0), 1),
        }
        for z in zones
    ]

    latest_model = (
        db.query(ModelEvaluation)
        .filter(ModelEvaluation.city_id == city.id, ModelEvaluation.is_selected.is_(True))
        .order_by(ModelEvaluation.created_at.desc())
        .first()
    )

    latest_forecast_date = (
        db.query(func.min(Forecast.forecast_date))
        .filter(Forecast.city_id == city.id, Forecast.horizon_days == 1)
        .scalar()
    )
    # Grab the most recent batch of horizon=1 forecasts
    latest_fc_max_created = (
        db.query(func.max(Forecast.forecast_date))
        .filter(Forecast.city_id == city.id, Forecast.horizon_days == 1)
        .scalar()
    )
    latest_forecast_total = 0.0
    if latest_fc_max_created:
        latest_forecast_date = latest_fc_max_created
        latest_fc_rows = (
            db.query(Forecast)
            .filter(
                Forecast.city_id == city.id,
                Forecast.forecast_date == latest_fc_max_created,
            )
            .order_by(Forecast.created_at.desc())
            .all()
        )
        seen_zones = set()
        for f in latest_fc_rows:
            if f.zone_id not in seen_zones:
                seen_zones.add(f.zone_id)
                latest_forecast_total += float(f.predicted_liters)

    latest_alloc = (
        db.query(AllocationRun)
        .filter(AllocationRun.city_id == city.id)
        .order_by(AllocationRun.created_at.desc())
        .first()
    )

    sim_count = (
        db.query(func.count(SimulationScenario.id))
        .filter(SimulationScenario.city_id == city.id)
        .scalar()
        or 0
    )

    return {
        "cities_count": cities_count,
        "active_city": {
            "id": city.id,
            "name": city.name,
            "region": city.region,
            "country": city.country,
            "is_synthetic": city.is_synthetic,
        },
        "zones_count": len(zones),
        "total_population": total_pop,
        "consumption_records": record_count,
        "date_range": date_range,
        "avg_daily_city_demand": avg_daily_city_demand,
        "latest_model": (
            {
                "model_name": latest_model.model_name,
                "val_rmse": latest_model.val_rmse,
                "val_mae": latest_model.val_mae,
                "val_r2": latest_model.val_r2,
                "test_rmse": latest_model.test_rmse,
                "test_mae": latest_model.test_mae,
                "test_r2": latest_model.test_r2,
                "training_run_id": latest_model.training_run_id,
            }
            if latest_model
            else None
        ),
        "latest_forecast_total": round(latest_forecast_total, 2),
        "latest_forecast_date": latest_forecast_date.isoformat() if latest_forecast_date else None,
        "latest_allocation": (
            {
                "id": latest_alloc.id,
                "label": latest_alloc.label,
                "total_available_supply": latest_alloc.total_available_supply,
                "total_predicted_demand": latest_alloc.total_predicted_demand,
                "total_allocated": latest_alloc.total_allocated,
                "total_unmet_demand": latest_alloc.total_unmet_demand,
                "improvement_percent": latest_alloc.improvement_percent,
                "min_requirements_feasible": latest_alloc.min_requirements_feasible,
                "shortage_warning": latest_alloc.shortage_warning,
            }
            if latest_alloc
            else None
        ),
        "simulations_count": int(sim_count),
        "recent_trend": recent_trend,
        "zone_breakdown": zone_breakdown,
    }
