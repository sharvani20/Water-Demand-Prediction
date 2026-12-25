from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy.orm import Session

from app.database import get_db
from app.models import City, Forecast, HistoricalConsumption, Zone
from app.schemas import ForecastRead, NextDayForecastRequest, SevenDayForecastRequest
from app.services.ml_pipeline import forecast_zone_recursive, load_city_model

router = APIRouter(prefix="/api/forecasts", tags=["Forecasts"])


def _run_forecast(
    db: Session,
    city_id: int,
    zone_id: int | None,
    horizon_days: int,
    daily_weather: list[dict] | None,
    default_temp_c: float | None,
    default_rainfall_mm: float | None,
    weather_note: str | None,
) -> list[ForecastRead]:
    city = db.query(City).filter(City.id == city_id).first()
    if not city:
        raise HTTPException(status_code=404, detail="City not found.")

    try:
        bundle, _ = load_city_model(city.id)
    except FileNotFoundError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc

    zq = db.query(Zone).filter(Zone.city_id == city.id)
    if zone_id is not None:
        zq = zq.filter(Zone.id == zone_id)
    zones = zq.order_by(Zone.priority_level.desc(), Zone.zone_code.asc()).all()
    if not zones:
        raise HTTPException(status_code=404, detail="No matching zones found for this city.")

    saved_reads: list[ForecastRead] = []
    for zone in zones:
        hist_rows = (
            db.query(HistoricalConsumption)
            .filter(HistoricalConsumption.zone_id == zone.id)
            .order_by(HistoricalConsumption.date.desc())
            .limit(30)
            .all()
        )
        if not hist_rows:
            continue
        hist_dicts = [
            {
                "date": r.date,
                "consumption_liters": r.consumption_liters,
                "temperature_c": r.temperature_c,
                "rainfall_mm": r.rainfall_mm,
            }
            for r in reversed(hist_rows)
        ]
        zone_info = {
            "id": zone.id,
            "zone_code": zone.zone_code,
            "zone_type": zone.zone_type,
            "population": zone.population,
            "priority_level": zone.priority_level,
        }
        preds = forecast_zone_recursive(
            bundle=bundle,
            zone_info=zone_info,
            recent_history=hist_dicts,
            horizon_days=horizon_days,
            daily_weather=daily_weather,
            default_temp_c=default_temp_c,
            default_rainfall_mm=default_rainfall_mm,
            weather_note=weather_note,
        )
        for p in preds:
            fc = Forecast(
                city_id=city.id,
                zone_id=zone.id,
                forecast_date=p["forecast_date"],
                horizon_days=p["horizon_days"],
                predicted_liters=p["predicted_liters"],
                model_name=p["model_name"],
                assumed_temperature_c=p["assumed_temperature_c"],
                assumed_rainfall_mm=p["assumed_rainfall_mm"],
                weather_source=p["weather_source"],
            )
            db.add(fc)
            db.flush()
            saved_reads.append(
                ForecastRead(
                    id=fc.id,
                    city_id=fc.city_id,
                    zone_id=fc.zone_id,
                    zone_code=zone.zone_code,
                    zone_type=zone.zone_type,
                    priority_level=zone.priority_level,
                    forecast_date=fc.forecast_date,
                    horizon_days=fc.horizon_days,
                    predicted_liters=fc.predicted_liters,
                    model_name=fc.model_name,
                    assumed_temperature_c=fc.assumed_temperature_c,
                    assumed_rainfall_mm=fc.assumed_rainfall_mm,
                    weather_source=fc.weather_source,
                    created_at=fc.created_at,
                )
            )

    if not saved_reads:
        raise HTTPException(
            status_code=400,
            detail="No historical consumption records found for the selected zone(s).",
        )
    db.commit()
    return saved_reads


@router.post("/next-day", response_model=list[ForecastRead])
def forecast_next_day(payload: NextDayForecastRequest, db: Session = Depends(get_db)):
    return _run_forecast(
        db=db,
        city_id=payload.city_id,
        zone_id=payload.zone_id,
        horizon_days=1,
        daily_weather=None,
        default_temp_c=payload.temperature_c,
        default_rainfall_mm=payload.rainfall_mm,
        weather_note=payload.weather_assumption_note,
    )


@router.post("/next-7-days", response_model=list[ForecastRead])
def forecast_next_7_days(payload: SevenDayForecastRequest, db: Session = Depends(get_db)):
    daily_weather = (
        [w.model_dump() for w in payload.daily_weather] if payload.daily_weather else None
    )
    return _run_forecast(
        db=db,
        city_id=payload.city_id,
        zone_id=payload.zone_id,
        horizon_days=7,
        daily_weather=daily_weather,
        default_temp_c=payload.default_temperature_c,
        default_rainfall_mm=payload.default_rainfall_mm,
        weather_note=payload.weather_assumption_note,
    )


@router.get("", response_model=list[ForecastRead])
def list_forecasts(
    city_id: int = Query(...),
    zone_id: int | None = Query(default=None),
    limit: int = Query(default=200, ge=1, le=2000),
    db: Session = Depends(get_db),
):
    q = (
        db.query(Forecast, Zone.zone_code, Zone.zone_type, Zone.priority_level)
        .join(Zone, Forecast.zone_id == Zone.id)
        .filter(Forecast.city_id == city_id)
    )
    if zone_id is not None:
        q = q.filter(Forecast.zone_id == zone_id)
    rows = q.order_by(Forecast.created_at.desc(), Forecast.forecast_date.asc()).limit(limit).all()
    return [
        ForecastRead(
            id=r.Forecast.id,
            city_id=r.Forecast.city_id,
            zone_id=r.Forecast.zone_id,
            zone_code=r.zone_code,
            zone_type=r.zone_type,
            priority_level=r.priority_level,
            forecast_date=r.Forecast.forecast_date,
            horizon_days=r.Forecast.horizon_days,
            predicted_liters=r.Forecast.predicted_liters,
            model_name=r.Forecast.model_name,
            assumed_temperature_c=r.Forecast.assumed_temperature_c,
            assumed_rainfall_mm=r.Forecast.assumed_rainfall_mm,
            weather_source=r.Forecast.weather_source,
            created_at=r.Forecast.created_at,
        )
        for r in rows
    ]
