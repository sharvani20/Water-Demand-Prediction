#!/usr/bin/env python3
"""
Seed the PostgreSQL database with:
  1. Provided synthetic DemoCity dataset (data/provided/)
  2. Optional generated synthetic city dataset (data/generated/synthmetro/)

Usage:
    python scripts/seed_database.py
"""

import csv
from datetime import date
from pathlib import Path
import sys

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "backend"))

from app.database import SessionLocal, init_db
from app.models import (
    City,
    DEFAULT_MIN_ESSENTIAL_RATIO,
    DEFAULT_PRIORITY_BY_TYPE,
    HistoricalConsumption,
    Zone,
)


def seed_dataset_folder(folder: Path, description: str) -> None:
    zones_csv = folder / "zones.csv"
    cons_csv = folder / "water_consumption.csv"
    if not zones_csv.exists() or not cons_csv.exists():
        print(f"Skipping {folder}: missing zones.csv or water_consumption.csv")
        return

    db = SessionLocal()
    try:
        city_map: dict[str, City] = {c.name.lower(): c for c in db.query(City).all()}
        zone_map: dict[tuple[int, str], Zone] = {
            (z.city_id, z.zone_code.lower()): z for z in db.query(Zone).all()
        }

        with zones_csv.open("r", encoding="utf-8-sig") as f:
            for row in csv.DictReader(f):
                cname = row["city"].strip()
                zcode = row["zone_id"].strip()
                ztype = row["zone_type"].strip()
                pop = int(float(row["population"]))
                priority = int(float(row["priority_level"]))

                city = city_map.get(cname.lower())
                if city is None:
                    city = City(
                        name=cname,
                        description=description,
                        is_synthetic=True,
                    )
                    db.add(city)
                    db.flush()
                    city_map[cname.lower()] = city

                zkey = (city.id, zcode.lower())
                if zkey not in zone_map:
                    zone = Zone(
                        city_id=city.id,
                        zone_code=zcode,
                        zone_type=ztype,
                        population=pop,
                        priority_level=priority,
                        min_essential_ratio=DEFAULT_MIN_ESSENTIAL_RATIO.get(ztype, 0.5),
                    )
                    db.add(zone)
                    db.flush()
                    zone_map[zkey] = zone

        db.commit()

        # Check existing records per city
        existing_keys = {
            (r.city_id, r.zone_id, r.date)
            for r in db.query(
                HistoricalConsumption.city_id,
                HistoricalConsumption.zone_id,
                HistoricalConsumption.date,
            ).all()
        }

        to_insert: list[HistoricalConsumption] = []
        with cons_csv.open("r", encoding="utf-8-sig") as f:
            for row in csv.DictReader(f):
                cname = row["city"].strip()
                zcode = row["zone_id"].strip()
                d = date.fromisoformat(row["date"].strip())
                city = city_map.get(cname.lower())
                if city is None:
                    continue
                zone = zone_map.get((city.id, zcode.lower()))
                if zone is None:
                    zone = Zone(
                        city_id=city.id,
                        zone_code=zcode,
                        zone_type="Residential",
                        population=1000,
                        priority_level=DEFAULT_PRIORITY_BY_TYPE["Residential"],
                        min_essential_ratio=DEFAULT_MIN_ESSENTIAL_RATIO["Residential"],
                    )
                    db.add(zone)
                    db.flush()
                    zone_map[(city.id, zcode.lower())] = zone

                key = (city.id, zone.id, d)
                if key in existing_keys:
                    continue
                existing_keys.add(key)
                to_insert.append(
                    HistoricalConsumption(
                        city_id=city.id,
                        zone_id=zone.id,
                        date=d,
                        consumption_liters=float(row["consumption_liters"]),
                        temperature_c=float(row["temperature_c"]),
                        rainfall_mm=float(row["rainfall_mm"]),
                        is_synthetic=True,
                    )
                )

        if to_insert:
            db.bulk_save_objects(to_insert)
            db.commit()
        print(f"Seeded {folder.name}: inserted {len(to_insert)} new consumption rows.")
    finally:
        db.close()


def main():
    init_db()
    seed_dataset_folder(
        ROOT / "data" / "provided",
        "SYNTHETIC DEMO DATASET provided with project (not real municipal data).",
    )
    gen_synth = ROOT / "data" / "generated" / "synthmetro"
    if gen_synth.exists():
        seed_dataset_folder(
            gen_synth,
            "SYNTHETIC GENERATED DATASET for multi-city demonstration (not real municipal data).",
        )


if __name__ == "__main__":
    main()
