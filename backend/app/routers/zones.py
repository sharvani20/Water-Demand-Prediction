from fastapi import APIRouter, Depends, HTTPException, Query, status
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
from app.schemas import ZoneCreate, ZonePriorityUpdate, ZoneRead, ZoneUpdate

router = APIRouter(prefix="/api/zones", tags=["Zones"])


def _zone_to_read(zone: Zone, db: Session) -> ZoneRead:
    stats = (
        db.query(
            func.count(HistoricalConsumption.id),
            func.avg(HistoricalConsumption.consumption_liters),
        )
        .filter(HistoricalConsumption.zone_id == zone.id)
        .first()
    )
    return ZoneRead(
        id=zone.id,
        city_id=zone.city_id,
        city_name=zone.city.name if zone.city else None,
        zone_code=zone.zone_code,
        zone_name=zone.zone_name,
        zone_type=zone.zone_type,
        population=zone.population,
        priority_level=zone.priority_level,
        min_essential_ratio=zone.min_essential_ratio,
        min_essential_liters=zone.min_essential_liters,
        record_count=int(stats[0] or 0),
        avg_consumption=round(float(stats[1]), 2) if stats[1] is not None else None,
    )


@router.get("/defaults")
def get_priority_defaults():
    return {
        "priority_by_type": DEFAULT_PRIORITY_BY_TYPE,
        "min_essential_ratio_by_type": DEFAULT_MIN_ESSENTIAL_RATIO,
    }


@router.get("", response_model=list[ZoneRead])
def list_zones(city_id: int | None = Query(default=None), db: Session = Depends(get_db)):
    q = db.query(Zone)
    if city_id is not None:
        q = q.filter(Zone.city_id == city_id)
    zones = q.order_by(Zone.city_id.asc(), Zone.priority_level.desc(), Zone.zone_code.asc()).all()
    return [_zone_to_read(z, db) for z in zones]


@router.post("", response_model=ZoneRead, status_code=status.HTTP_201_CREATED)
def create_zone(payload: ZoneCreate, db: Session = Depends(get_db)):
    city = db.query(City).filter(City.id == payload.city_id).first()
    if not city:
        raise HTTPException(status_code=404, detail="City not found.")

    zone_code = payload.zone_code.strip()
    existing = (
        db.query(Zone)
        .filter(Zone.city_id == city.id, func.lower(Zone.zone_code) == zone_code.lower())
        .first()
    )
    if existing:
        raise HTTPException(
            status_code=409,
            detail=f"Zone '{zone_code}' already exists in city '{city.name}'.",
        )

    zone_type = payload.zone_type.strip()
    priority = (
        payload.priority_level
        if payload.priority_level is not None
        else DEFAULT_PRIORITY_BY_TYPE.get(zone_type, 3)
    )
    min_ratio = (
        payload.min_essential_ratio
        if payload.min_essential_ratio is not None
        else DEFAULT_MIN_ESSENTIAL_RATIO.get(zone_type, 0.5)
    )

    zone = Zone(
        city_id=city.id,
        zone_code=zone_code,
        zone_name=payload.zone_name.strip() if payload.zone_name else None,
        zone_type=zone_type,
        population=payload.population,
        priority_level=priority,
        min_essential_ratio=min_ratio,
        min_essential_liters=payload.min_essential_liters,
    )
    db.add(zone)
    db.commit()
    db.refresh(zone)
    return _zone_to_read(zone, db)


@router.put("/{zone_id}", response_model=ZoneRead)
def update_zone(zone_id: int, payload: ZoneUpdate, db: Session = Depends(get_db)):
    zone = db.query(Zone).filter(Zone.id == zone_id).first()
    if not zone:
        raise HTTPException(status_code=404, detail="Zone not found.")
    if payload.zone_name is not None:
        zone.zone_name = payload.zone_name.strip() or None
    if payload.zone_type is not None:
        zone.zone_type = payload.zone_type.strip()
    if payload.population is not None:
        zone.population = payload.population
    if payload.priority_level is not None:
        zone.priority_level = payload.priority_level
    if payload.min_essential_ratio is not None:
        zone.min_essential_ratio = payload.min_essential_ratio
    if payload.min_essential_liters is not None:
        zone.min_essential_liters = payload.min_essential_liters
    db.commit()
    db.refresh(zone)
    return _zone_to_read(zone, db)


@router.patch("/{zone_id}/priority", response_model=ZoneRead)
def update_zone_priority(
    zone_id: int, payload: ZonePriorityUpdate, db: Session = Depends(get_db)
):
    zone = db.query(Zone).filter(Zone.id == zone_id).first()
    if not zone:
        raise HTTPException(status_code=404, detail="Zone not found.")
    zone.priority_level = payload.priority_level
    if payload.min_essential_ratio is not None:
        zone.min_essential_ratio = payload.min_essential_ratio
    db.commit()
    db.refresh(zone)
    return _zone_to_read(zone, db)


@router.delete("/{zone_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_zone(zone_id: int, db: Session = Depends(get_db)):
    zone = db.query(Zone).filter(Zone.id == zone_id).first()
    if not zone:
        raise HTTPException(status_code=404, detail="Zone not found.")
    db.delete(zone)
    db.commit()
    return None
