from datetime import date as DateType, datetime
from typing import Any
from pydantic import BaseModel, ConfigDict, Field


# ---------- Cities ----------

class CityCreate(BaseModel):
    name: str = Field(..., min_length=1, max_length=120)
    region: str | None = Field(default=None, max_length=120)
    country: str | None = Field(default=None, max_length=100)
    description: str | None = None
    is_synthetic: bool = True


class CityUpdate(BaseModel):
    name: str | None = Field(default=None, min_length=1, max_length=120)
    region: str | None = Field(default=None, max_length=120)
    country: str | None = Field(default=None, max_length=100)
    description: str | None = None
    is_synthetic: bool | None = None


class CityRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    name: str
    region: str | None
    country: str | None
    description: str | None
    is_synthetic: bool
    created_at: datetime
    zone_count: int = 0
    record_count: int = 0


# ---------- Zones ----------

class ZoneCreate(BaseModel):
    city_id: int
    zone_code: str = Field(..., min_length=1, max_length=50)
    zone_name: str | None = Field(default=None, max_length=120)
    zone_type: str = Field(..., min_length=1, max_length=50)
    population: int = Field(..., ge=0)
    priority_level: int | None = Field(default=None, ge=1, le=5)
    min_essential_ratio: float | None = Field(default=None, ge=0.0, le=1.0)
    min_essential_liters: float | None = Field(default=None, ge=0.0)


class ZoneUpdate(BaseModel):
    zone_name: str | None = Field(default=None, max_length=120)
    zone_type: str | None = Field(default=None, min_length=1, max_length=50)
    population: int | None = Field(default=None, ge=0)
    priority_level: int | None = Field(default=None, ge=1, le=5)
    min_essential_ratio: float | None = Field(default=None, ge=0.0, le=1.0)
    min_essential_liters: float | None = Field(default=None, ge=0.0)


class ZonePriorityUpdate(BaseModel):
    priority_level: int = Field(..., ge=1, le=5)
    min_essential_ratio: float | None = Field(default=None, ge=0.0, le=1.0)


class ZoneRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    city_id: int
    city_name: str | None = None
    zone_code: str
    zone_name: str | None
    zone_type: str
    population: int
    priority_level: int
    min_essential_ratio: float
    min_essential_liters: float | None
    record_count: int = 0
    avg_consumption: float | None = None


# ---------- Dataset Validation ----------

class ValidationIssue(BaseModel):
    row: int | None = None
    column: str | None = None
    severity: str = "error"  # error | warning
    message: str


class DatasetValidationResponse(BaseModel):
    dataset_type: str  # consumption | zones
    valid: bool
    total_rows: int
    valid_rows: int
    error_count: int
    warning_count: int
    missing_values: dict[str, int]
    duplicate_count: int
    required_columns: list[str]
    found_columns: list[str]
    missing_columns: list[str]
    date_range: str | None = None
    cities_detected: list[str]
    issues: list[ValidationIssue]
    preview: list[dict[str, Any]]


class DatasetUploadResponse(DatasetValidationResponse):
    inserted_rows: int
    updated_rows: int
    skipped_rows: int
    auto_registered_cities: list[str]


# ---------- ML Models ----------

class TrainRequest(BaseModel):
    city_id: int
    train_ratio: float = Field(default=0.70, ge=0.50, le=0.85)
    val_ratio: float = Field(default=0.15, ge=0.05, le=0.30)


class ModelEvaluationRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    city_id: int
    training_run_id: str
    model_name: str
    val_mae: float
    val_rmse: float
    val_r2: float
    test_mae: float
    test_rmse: float
    test_r2: float
    train_rows: int
    val_rows: int
    test_rows: int
    train_date_range: str
    val_date_range: str
    test_date_range: str
    is_selected: bool
    feature_importance: dict[str, float] | None = None
    created_at: datetime


# ---------- Forecasting ----------

class WeatherDayInput(BaseModel):
    date: DateType | None = None
    temperature_c: float = Field(..., ge=-40.0, le=60.0)
    rainfall_mm: float = Field(default=0.0, ge=0.0, le=1000.0)


class NextDayForecastRequest(BaseModel):
    city_id: int
    zone_id: int | None = None  # None => forecast all zones in the city
    temperature_c: float | None = Field(default=None, ge=-40.0, le=60.0)
    rainfall_mm: float | None = Field(default=None, ge=0.0, le=1000.0)
    weather_assumption_note: str | None = None


class SevenDayForecastRequest(BaseModel):
    city_id: int
    zone_id: int | None = None
    daily_weather: list[WeatherDayInput] | None = None
    default_temperature_c: float | None = Field(default=None, ge=-40.0, le=60.0)
    default_rainfall_mm: float | None = Field(default=None, ge=0.0, le=1000.0)
    weather_assumption_note: str | None = None


class ForecastRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    city_id: int
    zone_id: int
    zone_code: str | None = None
    zone_type: str | None = None
    priority_level: int | None = None
    forecast_date: DateType
    horizon_days: int
    predicted_liters: float
    model_name: str
    assumed_temperature_c: float
    assumed_rainfall_mm: float
    weather_source: str
    created_at: datetime


# ---------- Allocation ----------

class ZoneDemandOverride(BaseModel):
    zone_id: int
    predicted_demand: float | None = Field(default=None, ge=0.0)
    priority_level: int | None = Field(default=None, ge=1, le=5)
    min_essential_liters: float | None = Field(default=None, ge=0.0)


class AllocationRequest(BaseModel):
    city_id: int
    total_available_supply: float = Field(..., ge=0.0)
    target_date: DateType | None = None
    label: str = Field(default="Priority-Aware Optimization", max_length=120)
    use_latest_forecast: bool = True
    zone_overrides: list[ZoneDemandOverride] | None = None
    save_result: bool = True


class AllocationZoneOutput(BaseModel):
    zone_id: int
    zone_code: str
    zone_type: str
    population: int
    priority_level: int
    predicted_demand: float
    min_essential_required: float
    allocated_liters: float
    unmet_demand: float
    allocation_pct: float
    proportional_allocated: float
    proportional_unmet: float
    proportional_pct: float


class AllocationRunRead(BaseModel):
    id: int | None = None
    city_id: int
    city_name: str | None = None
    label: str
    target_date: DateType | None
    total_available_supply: float
    total_predicted_demand: float
    total_allocated: float
    total_unmet_demand: float
    remaining_supply: float
    min_requirements_feasible: bool
    solver_status: str
    shortage_warning: str | None
    weighted_unmet_optimized: float
    weighted_unmet_proportional: float
    improvement_percent: float
    created_at: datetime | None = None
    results: list[AllocationZoneOutput]


# ---------- Scenario Simulation ----------

class SimulationRequest(BaseModel):
    city_id: int
    baseline_supply: float | None = Field(default=None, ge=0.0)
    custom_supply: float | None = Field(default=None, ge=0.0)
    include_standard_scenarios: bool = True
    scenario_label: str | None = None
    save_results: bool = True


class SimulationScenarioRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    city_id: int
    scenario_name: str
    scenario_type: str
    shortage_percent: float
    baseline_supply: float
    available_supply: float
    total_demand: float
    total_allocated: float
    total_unmet: float
    min_requirements_feasible: bool
    shortage_warning: str | None
    weighted_unmet_optimized: float
    weighted_unmet_proportional: float
    improvement_percent: float
    zone_breakdown: list[dict[str, Any]]
    created_at: datetime
