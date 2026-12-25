import io
from datetime import datetime
from typing import Any

import pandas as pd

from app.schemas import DatasetValidationResponse, ValidationIssue

CONSUMPTION_REQUIRED_COLUMNS = [
    "city",
    "zone_id",
    "date",
    "consumption_liters",
    "temperature_c",
    "rainfall_mm",
]

ZONES_REQUIRED_COLUMNS = [
    "city",
    "zone_id",
    "zone_type",
    "population",
    "priority_level",
]

VALID_ZONE_TYPES = {"Hospital", "School", "Residential", "Commercial", "Industrial"}


def _decode_csv(content: bytes) -> pd.DataFrame:
    if not content or not content.strip():
        raise ValueError("Uploaded CSV file is empty.")
    try:
        text = content.decode("utf-8-sig")
    except UnicodeDecodeError:
        text = content.decode("latin-1")
    try:
        # Keep raw strings first so we can report accurate validation errors
        df = pd.read_csv(io.StringIO(text), dtype=str, keep_default_na=False)
    except Exception as exc:
        raise ValueError(f"Could not parse CSV file: {exc}") from exc
    if df.empty and len(df.columns) == 0:
        raise ValueError("CSV file contains no columns or rows.")
    df.columns = [c.strip() for c in df.columns]
    return df


def _is_blank(val: Any) -> bool:
    if val is None:
        return True
    s = str(val).strip()
    return s == "" or s.lower() in {"nan", "null", "none", "n/a", "na"}


def _parse_date(raw: str) -> datetime.date | None:
    s = raw.strip()
    for fmt in ("%Y-%m-%d", "%d-%m-%Y", "%Y/%m/%d", "%m/%d/%Y"):
        try:
            return datetime.strptime(s, fmt).date()
        except ValueError:
            continue
    return None


def validate_consumption_csv(
    content: bytes,
    max_issues: int = 100,
    preview_rows: int = 20,
) -> tuple[DatasetValidationResponse, list[dict[str, Any]]]:
    df = _decode_csv(content)
    found_cols = list(df.columns)
    missing_cols = [c for c in CONSUMPTION_REQUIRED_COLUMNS if c not in found_cols]

    issues: list[ValidationIssue] = []
    missing_values: dict[str, int] = {c: 0 for c in CONSUMPTION_REQUIRED_COLUMNS}

    if missing_cols:
        issues.append(
            ValidationIssue(
                severity="error",
                message=f"Missing required columns: {', '.join(missing_cols)}",
            )
        )
        preview = df.head(preview_rows).to_dict(orient="records")
        return (
            DatasetValidationResponse(
                dataset_type="consumption",
                valid=False,
                total_rows=len(df),
                valid_rows=0,
                error_count=len(issues),
                warning_count=0,
                missing_values=missing_values,
                duplicate_count=0,
                required_columns=CONSUMPTION_REQUIRED_COLUMNS,
                found_columns=found_cols,
                missing_columns=missing_cols,
                date_range=None,
                cities_detected=[],
                issues=issues,
                preview=preview,
            ),
            [],
        )

    valid_records: list[dict[str, Any]] = []
    seen_keys: set[tuple[str, str, str]] = set()
    duplicate_count = 0
    cities_detected: set[str] = set()
    dates_seen = []

    def add_issue(row_num: int, col: str, message: str, severity: str = "error") -> None:
        if len(issues) < max_issues:
            issues.append(
                ValidationIssue(row=row_num, column=col, severity=severity, message=message)
            )

    for idx, row in df.iterrows():
        csv_row_num = int(idx) + 2  # +1 for 0-index, +1 for header row
        row_ok = True

        for col in CONSUMPTION_REQUIRED_COLUMNS:
            if _is_blank(row[col]):
                missing_values[col] += 1
                add_issue(csv_row_num, col, f"Missing value in '{col}'.")
                row_ok = False

        city = str(row["city"]).strip()
        zone_code = str(row["zone_id"]).strip()
        if city:
            cities_detected.add(city)

        parsed_date = None
        raw_date = str(row["date"]).strip()
        if not _is_blank(raw_date):
            parsed_date = _parse_date(raw_date)
            if parsed_date is None:
                add_issue(
                    csv_row_num,
                    "date",
                    f"Invalid date '{raw_date}'. Use YYYY-MM-DD format.",
                )
                row_ok = False

        consumption = None
        raw_cons = str(row["consumption_liters"]).strip()
        if not _is_blank(raw_cons):
            try:
                consumption = float(raw_cons)
                if consumption < 0:
                    add_issue(
                        csv_row_num,
                        "consumption_liters",
                        f"Negative consumption '{raw_cons}' is not allowed.",
                    )
                    row_ok = False
            except ValueError:
                add_issue(
                    csv_row_num,
                    "consumption_liters",
                    f"Non-numeric consumption_liters '{raw_cons}'.",
                )
                row_ok = False

        temp = None
        raw_temp = str(row["temperature_c"]).strip()
        if not _is_blank(raw_temp):
            try:
                temp = float(raw_temp)
                if temp < -60 or temp > 65:
                    add_issue(
                        csv_row_num,
                        "temperature_c",
                        f"Out-of-range temperature '{raw_temp}°C' (-60 to 65 expected).",
                    )
                    row_ok = False
            except ValueError:
                add_issue(
                    csv_row_num,
                    "temperature_c",
                    f"Non-numeric temperature_c '{raw_temp}'.",
                )
                row_ok = False

        rain = None
        raw_rain = str(row["rainfall_mm"]).strip()
        if not _is_blank(raw_rain):
            try:
                rain = float(raw_rain)
                if rain < 0:
                    add_issue(
                        csv_row_num,
                        "rainfall_mm",
                        f"Negative rainfall '{raw_rain}' is not allowed.",
                    )
                    row_ok = False
            except ValueError:
                add_issue(
                    csv_row_num,
                    "rainfall_mm",
                    f"Non-numeric rainfall_mm '{raw_rain}'.",
                )
                row_ok = False

        if parsed_date is not None and city and zone_code:
            key = (city.lower(), zone_code.lower(), parsed_date.isoformat())
            if key in seen_keys:
                duplicate_count += 1
                add_issue(
                    csv_row_num,
                    "date",
                    f"Duplicate record for ({city}, {zone_code}, {parsed_date.isoformat()}).",
                    severity="warning",
                )
                row_ok = False
            else:
                seen_keys.add(key)

        if row_ok and parsed_date is not None and consumption is not None and temp is not None and rain is not None:
            dates_seen.append(parsed_date)
            valid_records.append(
                {
                    "city": city,
                    "zone_id": zone_code,
                    "date": parsed_date,
                    "consumption_liters": consumption,
                    "temperature_c": temp,
                    "rainfall_mm": rain,
                }
            )

    error_count = sum(1 for i in issues if i.severity == "error")
    warning_count = sum(1 for i in issues if i.severity == "warning")
    # Count exact errors beyond cap
    missing_total = sum(missing_values.values())
    if error_count == 0 and duplicate_count == 0 and missing_total == 0:
        is_valid = len(valid_records) > 0
    else:
        is_valid = False

    date_range = None
    if dates_seen:
        date_range = f"{min(dates_seen).isoformat()} to {max(dates_seen).isoformat()}"

    preview = df.head(preview_rows).to_dict(orient="records")
    return (
        DatasetValidationResponse(
            dataset_type="consumption",
            valid=is_valid,
            total_rows=len(df),
            valid_rows=len(valid_records),
            error_count=max(error_count, len(df) - len(valid_records) - duplicate_count),
            warning_count=max(warning_count, duplicate_count),
            missing_values=missing_values,
            duplicate_count=duplicate_count,
            required_columns=CONSUMPTION_REQUIRED_COLUMNS,
            found_columns=found_cols,
            missing_columns=[],
            date_range=date_range,
            cities_detected=sorted(cities_detected),
            issues=issues,
            preview=preview,
        ),
        valid_records,
    )


def validate_zones_csv(
    content: bytes,
    max_issues: int = 100,
    preview_rows: int = 20,
) -> tuple[DatasetValidationResponse, list[dict[str, Any]]]:
    df = _decode_csv(content)
    found_cols = list(df.columns)
    missing_cols = [c for c in ZONES_REQUIRED_COLUMNS if c not in found_cols]

    issues: list[ValidationIssue] = []
    missing_values: dict[str, int] = {c: 0 for c in ZONES_REQUIRED_COLUMNS}

    if missing_cols:
        issues.append(
            ValidationIssue(
                severity="error",
                message=f"Missing required columns: {', '.join(missing_cols)}",
            )
        )
        preview = df.head(preview_rows).to_dict(orient="records")
        return (
            DatasetValidationResponse(
                dataset_type="zones",
                valid=False,
                total_rows=len(df),
                valid_rows=0,
                error_count=len(issues),
                warning_count=0,
                missing_values=missing_values,
                duplicate_count=0,
                required_columns=ZONES_REQUIRED_COLUMNS,
                found_columns=found_cols,
                missing_columns=missing_cols,
                date_range=None,
                cities_detected=[],
                issues=issues,
                preview=preview,
            ),
            [],
        )

    valid_records: list[dict[str, Any]] = []
    seen_keys: set[tuple[str, str]] = set()
    duplicate_count = 0
    cities_detected: set[str] = set()

    def add_issue(row_num: int, col: str, message: str, severity: str = "error") -> None:
        if len(issues) < max_issues:
            issues.append(
                ValidationIssue(row=row_num, column=col, severity=severity, message=message)
            )

    for idx, row in df.iterrows():
        csv_row_num = int(idx) + 2
        row_ok = True

        for col in ZONES_REQUIRED_COLUMNS:
            if _is_blank(row[col]):
                missing_values[col] += 1
                add_issue(csv_row_num, col, f"Missing value in '{col}'.")
                row_ok = False

        city = str(row["city"]).strip()
        zone_code = str(row["zone_id"]).strip()
        zone_type = str(row["zone_type"]).strip()
        if city:
            cities_detected.add(city)

        if not _is_blank(zone_type) and zone_type not in VALID_ZONE_TYPES:
            # Normalize case match if possible
            matched = next((t for t in VALID_ZONE_TYPES if t.lower() == zone_type.lower()), None)
            if matched:
                zone_type = matched
            else:
                add_issue(
                    csv_row_num,
                    "zone_type",
                    f"Unrecognized zone_type '{zone_type}'. Expected one of: {', '.join(sorted(VALID_ZONE_TYPES))}.",
                    severity="warning",
                )

        population = None
        raw_pop = str(row["population"]).strip()
        if not _is_blank(raw_pop):
            try:
                pop_float = float(raw_pop)
                if pop_float < 0 or not pop_float.is_integer():
                    add_issue(
                        csv_row_num,
                        "population",
                        f"Population '{raw_pop}' must be a non-negative integer.",
                    )
                    row_ok = False
                else:
                    population = int(pop_float)
            except ValueError:
                add_issue(
                    csv_row_num,
                    "population",
                    f"Non-numeric population '{raw_pop}'.",
                )
                row_ok = False

        priority = None
        raw_pri = str(row["priority_level"]).strip()
        if not _is_blank(raw_pri):
            try:
                pri_float = float(raw_pri)
                if not pri_float.is_integer() or int(pri_float) < 1 or int(pri_float) > 5:
                    add_issue(
                        csv_row_num,
                        "priority_level",
                        f"priority_level '{raw_pri}' must be an integer between 1 and 5.",
                    )
                    row_ok = False
                else:
                    priority = int(pri_float)
            except ValueError:
                add_issue(
                    csv_row_num,
                    "priority_level",
                    f"Non-numeric priority_level '{raw_pri}'.",
                )
                row_ok = False

        if city and zone_code:
            key = (city.lower(), zone_code.lower())
            if key in seen_keys:
                duplicate_count += 1
                add_issue(
                    csv_row_num,
                    "zone_id",
                    f"Duplicate zone entry for ({city}, {zone_code}).",
                    severity="warning",
                )
                row_ok = False
            else:
                seen_keys.add(key)

        if row_ok and population is not None and priority is not None:
            record: dict[str, Any] = {
                "city": city,
                "zone_id": zone_code,
                "zone_type": zone_type,
                "population": population,
                "priority_level": priority,
            }
            if "zone_name" in df.columns and not _is_blank(row.get("zone_name")):
                record["zone_name"] = str(row["zone_name"]).strip()
            if "min_essential_ratio" in df.columns and not _is_blank(row.get("min_essential_ratio")):
                try:
                    ratio = float(str(row["min_essential_ratio"]).strip())
                    if 0 <= ratio <= 1:
                        record["min_essential_ratio"] = ratio
                except ValueError:
                    pass
            valid_records.append(record)

    error_count = sum(1 for i in issues if i.severity == "error")
    warning_count = sum(1 for i in issues if i.severity == "warning")
    is_valid = error_count == 0 and duplicate_count == 0 and len(valid_records) > 0

    preview = df.head(preview_rows).to_dict(orient="records")
    return (
        DatasetValidationResponse(
            dataset_type="zones",
            valid=is_valid,
            total_rows=len(df),
            valid_rows=len(valid_records),
            error_count=error_count,
            warning_count=warning_count,
            missing_values=missing_values,
            duplicate_count=duplicate_count,
            required_columns=ZONES_REQUIRED_COLUMNS,
            found_columns=found_cols,
            missing_columns=[],
            date_range=None,
            cities_detected=sorted(cities_detected),
            issues=issues,
            preview=preview,
        ),
        valid_records,
    )
