from pathlib import Path
from app.services.csv_validator import validate_consumption_csv, validate_zones_csv

ROOT = Path(__file__).resolve().parent.parent.parent


def test_provided_zones_csv_is_valid():
    content = (ROOT / "data" / "provided" / "zones.csv").read_bytes()
    report, records = validate_zones_csv(content)
    assert report.valid is True
    assert report.total_rows == 5
    assert len(records) == 5
    assert report.duplicate_count == 0
    assert report.error_count == 0
    assert report.cities_detected == ["DemoCity"]


def test_provided_consumption_csv_is_valid():
    content = (ROOT / "data" / "provided" / "water_consumption.csv").read_bytes()
    report, records = validate_consumption_csv(content)
    assert report.valid is True
    assert report.total_rows == 5480
    assert len(records) == 5480
    assert report.duplicate_count == 0
    assert report.error_count == 0
    assert "2023-01-01 to 2025-12-31" == report.date_range


def test_missing_required_columns_detected():
    bad = b"city,zone_id,date\nTestCity,Z01,2025-01-01\n"
    report, records = validate_consumption_csv(bad)
    assert report.valid is False
    assert "consumption_liters" in report.missing_columns
    assert "temperature_c" in report.missing_columns
    assert "rainfall_mm" in report.missing_columns
    assert records == []


def test_missing_values_and_invalid_types_detected():
    csv_data = (
        b"city,zone_id,date,consumption_liters,temperature_c,rainfall_mm\n"
        b"CityA,Z01,2025-01-01,,25.0,0.0\n"
        b"CityA,Z01,not-a-date,5000,25.0,0.0\n"
        b"CityA,Z01,2025-01-03,-200,25.0,0.0\n"
        b"CityA,Z01,2025-01-04,5000,24.5,0.0\n"
    )
    report, records = validate_consumption_csv(csv_data)
    assert report.valid is False
    assert report.missing_values["consumption_liters"] == 1
    assert report.error_count >= 3
    assert len(records) == 1
    assert records[0]["date"].isoformat() == "2025-01-04"


def test_duplicate_records_detected():
    csv_data = (
        b"city,zone_id,date,consumption_liters,temperature_c,rainfall_mm\n"
        b"CityA,Z01,2025-01-01,1000,24.0,0.0\n"
        b"CityA,Z01,2025-01-01,1050,24.1,0.0\n"
    )
    report, records = validate_consumption_csv(csv_data)
    assert report.valid is False
    assert report.duplicate_count == 1
    assert len(records) == 1


def test_zones_validation_catches_invalid_priority_and_duplicate():
    csv_data = (
        b"city,zone_id,zone_type,population,priority_level\n"
        b"CityX,Z01,Hospital,500,5\n"
        b"CityX,Z01,Hospital,500,5\n"
        b"CityX,Z02,Residential,2000,9\n"
    )
    report, records = validate_zones_csv(csv_data)
    assert report.valid is False
    assert report.duplicate_count == 1
    assert report.error_count == 1
    assert len(records) == 1
