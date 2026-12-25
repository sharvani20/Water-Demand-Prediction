from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy import func
from sqlalchemy.orm import Session

from app.database import get_db
from app.models import City, HistoricalConsumption, Zone
from app.schemas import CityCreate, CityRead, CityUpdate

router = APIRouter(prefix="/api/cities", tags=["Cities"])


def _city_to_read(city: City, db: Session) -> CityRead:
    zone_count = db.query(func.count(Zone.id)).filter(Zone.city_id == city.id).scalar() or 0
    record_count = (
        db.query(func.count(HistoricalConsumption.id))
        .filter(HistoricalConsumption.city_id == city.id)
        .scalar()
        or 0
    )
    return CityRead(
        id=city.id,
        name=city.name,
        region=city.region,
        country=city.country,
        description=city.description,
        is_synthetic=city.is_synthetic,
        created_at=city.created_at,
        zone_count=int(zone_count),
        record_count=int(record_count),
    )


@router.get("", response_model=list[CityRead])
def list_cities(db: Session = Depends(get_db)):
    cities = db.query(City).order_by(City.name.asc()).all()
    return [_city_to_read(c, db) for c in cities]


@router.post("", response_model=CityRead, status_code=status.HTTP_201_CREATED)
def create_city(payload: CityCreate, db: Session = Depends(get_db)):
    name = payload.name.strip()
    existing = db.query(City).filter(func.lower(City.name) == name.lower()).first()
    if existing:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail=f"City '{name}' is already registered.",
        )
    city = City(
        name=name,
        region=payload.region.strip() if payload.region else None,
        country=payload.country.strip() if payload.country else None,
        description=payload.description.strip() if payload.description else None,
        is_synthetic=payload.is_synthetic,
    )
    db.add(city)
    db.commit()
    db.refresh(city)
    return _city_to_read(city, db)


@router.get("/{city_id}", response_model=CityRead)
def get_city(city_id: int, db: Session = Depends(get_db)):
    city = db.query(City).filter(City.id == city_id).first()
    if not city:
        raise HTTPException(status_code=404, detail="City not found.")
    return _city_to_read(city, db)


@router.put("/{city_id}", response_model=CityRead)
def update_city(city_id: int, payload: CityUpdate, db: Session = Depends(get_db)):
    city = db.query(City).filter(City.id == city_id).first()
    if not city:
        raise HTTPException(status_code=404, detail="City not found.")
    if payload.name is not None:
        new_name = payload.name.strip()
        dup = (
            db.query(City)
            .filter(func.lower(City.name) == new_name.lower(), City.id != city_id)
            .first()
        )
        if dup:
            raise HTTPException(status_code=409, detail=f"City '{new_name}' already exists.")
        city.name = new_name
    if payload.region is not None:
        city.region = payload.region.strip() or None
    if payload.country is not None:
        city.country = payload.country.strip() or None
    if payload.description is not None:
        city.description = payload.description.strip() or None
    if payload.is_synthetic is not None:
        city.is_synthetic = payload.is_synthetic
    db.commit()
    db.refresh(city)
    return _city_to_read(city, db)


@router.delete("/{city_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_city(city_id: int, db: Session = Depends(get_db)):
    city = db.query(City).filter(City.id == city_id).first()
    if not city:
        raise HTTPException(status_code=404, detail="City not found.")
    db.delete(city)
    db.commit()
    return None
