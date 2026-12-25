from datetime import date

from fastapi import APIRouter, Depends, File, Form, HTTPException, Query, UploadFile
from sqlalchemy import func
from sqlalchemy.orm import Session

from app.database import get_db
from app.models import (
    City,
    DEFAULT_MIN_ESSENTIAL_RATIO,
    DEFAULT_PRIORITY_BY_TYPE,
    HistoricalConsumption,
    Zone,
)
from app.schemas import DatasetUploadResponse, DatasetValidationResponse
from app.services.csv_validator import validate_consumption_csv, validate_zones_csv

router = APIRouter(prefix="/api/datasets", tags=["Datasets"])


@router.post("/preview", response_model=DatasetValidationResponse)
async def preview_csv(
    dataset_type: str = Form(..., pattern="^(consumption|zones)$"),
    file: UploadFile = File(...),
):
    content = await file.read()
    try:
        if dataset_type == "consumption":
            report, _ = validate_consumption_csv(content)
        else:
            report, _ = validate_zones_csv(content)
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc
    return report


@router.post("/upload-zones", response_model=DatasetUploadResponse)
async def upload_zones_csv(
    file: UploadFile = File(...),
    is_synthetic: bool = Form(default=True),
    db: Session = Depends(get_db),
):
    content = await file.read()
    try:
        report, valid_records = validate_zones_csv(content)
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc

    if not valid_records:
        raise HTTPException(
            status_code=400,
            detail={
                "message": "No valid zone records found in CSV.",
                "validation": report.model_dump(),
            },
        )

    inserted = 0
    updated = 0
    auto_cities: list[str] = []
    city_cache: dict[str, City] = {
        c.name.lower(): c for c in db.query(City).all()
    }

    for rec in valid_records:
        ckey = rec["city"].lower()
        city = city_cache.get(ckey)
        if city is None:
            city = City(
                name=rec["city"],
                description="Auto-registered from zones CSV upload.",
                is_synthetic=is_synthetic,
            )
            db.add(city)
            db.flush()
            city_cache[ckey] = city
            auto_cities.append(city.name)

        existing = (
            db.query(Zone)
            .filter(
                Zone.city_id == city.id,
                func.lower(Zone.zone_code) == rec["zone_id"].lower(),
            )
            .first()
        )
        default_ratio = DEFAULT_MIN_ESSENTIAL_RATIO.get(rec["zone_type"], 0.5)
        if existing:
            existing.zone_type = rec["zone_type"]
            existing.population = rec["population"]
            existing.priority_level = rec["priority_level"]
            if "zone_name" in rec:
                existing.zone_name = rec["zone_name"]
            if "min_essential_ratio" in rec:
                existing.min_essential_ratio = rec["min_essential_ratio"]
            updated += 1
        else:
            zone = Zone(
                city_id=city.id,
                zone_code=rec["zone_id"],
                zone_name=rec.get("zone_name"),
                zone_type=rec["zone_type"],
                population=rec["population"],
                priority_level=rec["priority_level"],
                min_essential_ratio=rec.get("min_essential_ratio", default_ratio),
            )
            db.add(zone)
            inserted += 1

    db.commit()
    skipped = report.total_rows - len(valid_records)
    return DatasetUploadResponse(
        **report.model_dump(),
        inserted_rows=inserted,
        updated_rows=updated,
        skipped_rows=skipped,
        auto_registered_cities=auto_cities,
    )


@router.post("/upload-consumption", response_model=DatasetUploadResponse)
async def upload_consumption_csv(
    file: UploadFile = File(...),
    is_synthetic: bool = Form(default=True),
    auto_create_missing_zones: bool = Form(default=True),
    db: Session = Depends(get_db),
):
    content = await file.read()
    try:
        report, valid_records = validate_consumption_csv(content)
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc

    if not valid_records:
        raise HTTPException(
            status_code=400,
            detail={
                "message": "No valid historical consumption records found in CSV.",
                "validation": report.model_dump(),
            },
        )

    city_cache: dict[str, City] = {c.name.lower(): c for c in db.query(City).all()}
    zone_cache: dict[tuple[int, str], Zone] = {
        (z.city_id, z.zone_code.lower()): z for z in db.query(Zone).all()
    }
    auto_cities: list[str] = []

    # Pre-resolve cities and zones
    needed_city_ids: set[int] = set()
    for rec in valid_records:
        ckey = rec["city"].lower()
        city = city_cache.get(ckey)
        if city is None:
            city = City(
                name=rec["city"],
                description="Auto-registered from consumption CSV upload.",
                is_synthetic=is_synthetic,
            )
            db.add(city)
            db.flush()
            city_cache[ckey] = city
            auto_cities.append(city.name)
        needed_city_ids.add(city.id)

        zkey = (city.id, rec["zone_id"].lower())
        if zkey not in zone_cache:
            if not auto_create_missing_zones:
                raise HTTPException(
                    status_code=400,
                    detail=(
                        f"Zone '{rec['zone_id']}' is not registered in city '{city.name}'. "
                        "Upload zones CSV first or enable auto-registration."
                    ),
                )
            zone = Zone(
                city_id=city.id,
                zone_code=rec["zone_id"],
                zone_type="Residential",
                population=1000,
                priority_level=DEFAULT_PRIORITY_BY_TYPE["Residential"],
                min_essential_ratio=DEFAULT_MIN_ESSENTIAL_RATIO["Residential"],
            )
            db.add(zone)
            db.flush()
            zone_cache[zkey] = zone

    # Load existing records for affected cities to upsert efficiently
    existing_map: dict[tuple[int, int, date], HistoricalConsumption] = {}
    if needed_city_ids:
        existing_rows = (
            db.query(HistoricalConsumption)
            .filter(HistoricalConsumption.city_id.in_(list(needed_city_ids)))
            .all()
        )
        for row in existing_rows:
            existing_map[(row.city_id, row.zone_id, row.date)] = row

    inserted = 0
    updated = 0
    new_objects: list[HistoricalConsumption] = []
    for rec in valid_records:
        city = city_cache[rec["city"].lower()]
        zone = zone_cache[(city.id, rec["zone_id"].lower())]
        key = (city.id, zone.id, rec["date"])
        existing = existing_map.get(key)
        if existing:
            existing.consumption_liters = rec["consumption_liters"]
            existing.temperature_c = rec["temperature_c"]
            existing.rainfall_mm = rec["rainfall_mm"]
            existing.is_synthetic = is_synthetic
            updated += 1
        else:
            obj = HistoricalConsumption(
                city_id=city.id,
                zone_id=zone.id,
                date=rec["date"],
                consumption_liters=rec["consumption_liters"],
                temperature_c=rec["temperature_c"],
                rainfall_mm=rec["rainfall_mm"],
                is_synthetic=is_synthetic,
            )
            new_objects.append(obj)
            existing_map[key] = obj
            inserted += 1

    if new_objects:
        db.add_all(new_objects)
    db.commit()

    skipped = report.total_rows - len(valid_records)
    return DatasetUploadResponse(
        **report.model_dump(),
        inserted_rows=inserted,
        updated_rows=updated,
        skipped_rows=skipped,
        auto_registered_cities=auto_cities,
    )


@router.get("/history")
def get_historical_consumption(
    city_id: int = Query(...),
    zone_id: int | None = Query(default=None),
    start_date: date | None = Query(default=None),
    end_date: date | None = Query(default=None),
    limit: int = Query(default=1000, ge=1, le=10000),
    db: Session = Depends(get_db),
):
    q = (
        db.query(HistoricalConsumption, Zone.zone_code, Zone.zone_type)
        .join(Zone, HistoricalConsumption.zone_id == Zone.id)
        .filter(HistoricalConsumption.city_id == city_id)
    )
    if zone_id is not None:
        q = q.filter(HistoricalConsumption.zone_id == zone_id)
    if start_date is not None:
        q = q.filter(HistoricalConsumption.date >= start_date)
    if end_date is not None:
        q = q.filter(HistoricalConsumption.date <= end_date)

    rows = q.order_by(HistoricalConsumption.date.desc(), Zone.zone_code.asc()).limit(limit).all()
    rows.reverse()
    return [
        {
            "id": r.HistoricalConsumption.id,
            "city_id": r.HistoricalConsumption.city_id,
            "zone_id": r.HistoricalConsumption.zone_id,
            "zone_code": r.zone_code,
            "zone_type": r.zone_type,
            "date": r.HistoricalConsumption.date.isoformat(),
            "consumption_liters": r.HistoricalConsumption.consumption_liters,
            "temperature_c": r.HistoricalConsumption.temperature_c,
            "rainfall_mm": r.HistoricalConsumption.rainfall_mm,
            "is_synthetic": r.HistoricalConsumption.is_synthetic,
        }
        for r in rows
    ]
