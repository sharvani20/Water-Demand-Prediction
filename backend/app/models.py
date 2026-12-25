from datetime import date, datetime
from typing import Optional
from sqlalchemy import (
    Boolean,
    CheckConstraint,
    Date,
    DateTime,
    Float,
    ForeignKey,
    Index,
    Integer,
    JSON,
    String,
    Text,
    UniqueConstraint,
    func,
)
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.database import Base


DEFAULT_PRIORITY_BY_TYPE: dict[str, int] = {
    "Hospital": 5,
    "School": 4,
    "Residential": 3,
    "Commercial": 2,
    "Industrial": 1,
}

# Default minimum essential fraction of predicted demand when not overridden
DEFAULT_MIN_ESSENTIAL_RATIO: dict[str, float] = {
    "Hospital": 0.80,
    "School": 0.55,
    "Residential": 0.50,
    "Commercial": 0.25,
    "Industrial": 0.15,
}


class City(Base):
    __tablename__ = "cities"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, index=True)
    name: Mapped[str] = mapped_column(String(120), unique=True, nullable=False, index=True)
    region: Mapped[Optional[str]] = mapped_column(String(120), nullable=True)
    country: Mapped[Optional[str]] = mapped_column(String(100), nullable=True)
    description: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    is_synthetic: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), nullable=False
    )

    zones: Mapped[list["Zone"]] = relationship(
        "Zone", back_populates="city", cascade="all, delete-orphan"
    )
    consumption_records: Mapped[list["HistoricalConsumption"]] = relationship(
        "HistoricalConsumption", back_populates="city", cascade="all, delete-orphan"
    )
    model_evaluations: Mapped[list["ModelEvaluation"]] = relationship(
        "ModelEvaluation", back_populates="city", cascade="all, delete-orphan"
    )
    forecasts: Mapped[list["Forecast"]] = relationship(
        "Forecast", back_populates="city", cascade="all, delete-orphan"
    )
    allocation_runs: Mapped[list["AllocationRun"]] = relationship(
        "AllocationRun", back_populates="city", cascade="all, delete-orphan"
    )
    simulations: Mapped[list["SimulationScenario"]] = relationship(
        "SimulationScenario", back_populates="city", cascade="all, delete-orphan"
    )


class Zone(Base):
    __tablename__ = "zones"
    __table_args__ = (
        UniqueConstraint("city_id", "zone_code", name="uq_city_zone_code"),
        CheckConstraint("population >= 0", name="ck_zone_population_nonneg"),
        CheckConstraint(
            "priority_level >= 1 AND priority_level <= 5",
            name="ck_zone_priority_range",
        ),
        CheckConstraint(
            "min_essential_ratio >= 0 AND min_essential_ratio <= 1",
            name="ck_zone_min_ratio_range",
        ),
    )

    id: Mapped[int] = mapped_column(Integer, primary_key=True, index=True)
    city_id: Mapped[int] = mapped_column(
        Integer, ForeignKey("cities.id", ondelete="CASCADE"), nullable=False, index=True
    )
    zone_code: Mapped[str] = mapped_column(String(50), nullable=False)
    zone_name: Mapped[Optional[str]] = mapped_column(String(120), nullable=True)
    zone_type: Mapped[str] = mapped_column(String(50), nullable=False)
    population: Mapped[int] = mapped_column(Integer, nullable=False)
    priority_level: Mapped[int] = mapped_column(Integer, nullable=False)
    min_essential_ratio: Mapped[float] = mapped_column(Float, nullable=False, default=0.5)
    min_essential_liters: Mapped[Optional[float]] = mapped_column(Float, nullable=True)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), nullable=False
    )
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        server_default=func.now(),
        onupdate=func.now(),
        nullable=False,
    )

    city: Mapped["City"] = relationship("City", back_populates="zones")
    consumption_records: Mapped[list["HistoricalConsumption"]] = relationship(
        "HistoricalConsumption", back_populates="zone", cascade="all, delete-orphan"
    )
    forecasts: Mapped[list["Forecast"]] = relationship(
        "Forecast", back_populates="zone", cascade="all, delete-orphan"
    )
    allocation_results: Mapped[list["AllocationResult"]] = relationship(
        "AllocationResult", back_populates="zone", cascade="all, delete-orphan"
    )


class HistoricalConsumption(Base):
    __tablename__ = "historical_consumption"
    __table_args__ = (
        UniqueConstraint("city_id", "zone_id", "date", name="uq_city_zone_date"),
        CheckConstraint("consumption_liters >= 0", name="ck_consumption_nonneg"),
        CheckConstraint("rainfall_mm >= 0", name="ck_rainfall_nonneg"),
        Index("ix_hist_city_date", "city_id", "date"),
        Index("ix_hist_zone_date", "zone_id", "date"),
    )

    id: Mapped[int] = mapped_column(Integer, primary_key=True, index=True)
    city_id: Mapped[int] = mapped_column(
        Integer, ForeignKey("cities.id", ondelete="CASCADE"), nullable=False
    )
    zone_id: Mapped[int] = mapped_column(
        Integer, ForeignKey("zones.id", ondelete="CASCADE"), nullable=False
    )
    date: Mapped[date] = mapped_column(Date, nullable=False)
    consumption_liters: Mapped[float] = mapped_column(Float, nullable=False)
    temperature_c: Mapped[float] = mapped_column(Float, nullable=False)
    rainfall_mm: Mapped[float] = mapped_column(Float, nullable=False)
    is_synthetic: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), nullable=False
    )

    city: Mapped["City"] = relationship("City", back_populates="consumption_records")
    zone: Mapped["Zone"] = relationship("Zone", back_populates="consumption_records")


class ModelEvaluation(Base):
    __tablename__ = "model_evaluations"
    __table_args__ = (Index("ix_model_eval_city_run", "city_id", "training_run_id"),)

    id: Mapped[int] = mapped_column(Integer, primary_key=True, index=True)
    city_id: Mapped[int] = mapped_column(
        Integer, ForeignKey("cities.id", ondelete="CASCADE"), nullable=False
    )
    training_run_id: Mapped[str] = mapped_column(String(64), nullable=False)
    model_name: Mapped[str] = mapped_column(String(64), nullable=False)
    val_mae: Mapped[float] = mapped_column(Float, nullable=False)
    val_rmse: Mapped[float] = mapped_column(Float, nullable=False)
    val_r2: Mapped[float] = mapped_column(Float, nullable=False)
    test_mae: Mapped[float] = mapped_column(Float, nullable=False)
    test_rmse: Mapped[float] = mapped_column(Float, nullable=False)
    test_r2: Mapped[float] = mapped_column(Float, nullable=False)
    train_rows: Mapped[int] = mapped_column(Integer, nullable=False)
    val_rows: Mapped[int] = mapped_column(Integer, nullable=False)
    test_rows: Mapped[int] = mapped_column(Integer, nullable=False)
    train_date_range: Mapped[str] = mapped_column(String(64), nullable=False)
    val_date_range: Mapped[str] = mapped_column(String(64), nullable=False)
    test_date_range: Mapped[str] = mapped_column(String(64), nullable=False)
    is_selected: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    artifact_path: Mapped[Optional[str]] = mapped_column(String(255), nullable=True)
    feature_importance: Mapped[Optional[dict]] = mapped_column(JSON, nullable=True)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), nullable=False
    )

    city: Mapped["City"] = relationship("City", back_populates="model_evaluations")


class Forecast(Base):
    __tablename__ = "forecasts"
    __table_args__ = (Index("ix_forecasts_city_date", "city_id", "forecast_date"),)

    id: Mapped[int] = mapped_column(Integer, primary_key=True, index=True)
    city_id: Mapped[int] = mapped_column(
        Integer, ForeignKey("cities.id", ondelete="CASCADE"), nullable=False
    )
    zone_id: Mapped[int] = mapped_column(
        Integer, ForeignKey("zones.id", ondelete="CASCADE"), nullable=False
    )
    forecast_date: Mapped[date] = mapped_column(Date, nullable=False)
    horizon_days: Mapped[int] = mapped_column(Integer, nullable=False, default=1)
    predicted_liters: Mapped[float] = mapped_column(Float, nullable=False)
    model_name: Mapped[str] = mapped_column(String(64), nullable=False)
    assumed_temperature_c: Mapped[float] = mapped_column(Float, nullable=False)
    assumed_rainfall_mm: Mapped[float] = mapped_column(Float, nullable=False)
    weather_source: Mapped[str] = mapped_column(
        String(120), nullable=False, default="Assumed from recent historical average"
    )
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), nullable=False
    )

    city: Mapped["City"] = relationship("City", back_populates="forecasts")
    zone: Mapped["Zone"] = relationship("Zone", back_populates="forecasts")


class AllocationRun(Base):
    __tablename__ = "allocation_runs"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, index=True)
    city_id: Mapped[int] = mapped_column(
        Integer, ForeignKey("cities.id", ondelete="CASCADE"), nullable=False, index=True
    )
    label: Mapped[str] = mapped_column(String(120), nullable=False, default="Manual Allocation")
    target_date: Mapped[Optional[date]] = mapped_column(Date, nullable=True)
    total_available_supply: Mapped[float] = mapped_column(Float, nullable=False)
    total_predicted_demand: Mapped[float] = mapped_column(Float, nullable=False)
    total_allocated: Mapped[float] = mapped_column(Float, nullable=False)
    total_unmet_demand: Mapped[float] = mapped_column(Float, nullable=False)
    remaining_supply: Mapped[float] = mapped_column(Float, nullable=False)
    min_requirements_feasible: Mapped[bool] = mapped_column(Boolean, nullable=False)
    solver_status: Mapped[str] = mapped_column(String(64), nullable=False)
    shortage_warning: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    weighted_unmet_optimized: Mapped[float] = mapped_column(Float, nullable=False)
    weighted_unmet_proportional: Mapped[float] = mapped_column(Float, nullable=False)
    improvement_percent: Mapped[float] = mapped_column(Float, nullable=False)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), nullable=False
    )

    city: Mapped["City"] = relationship("City", back_populates="allocation_runs")
    results: Mapped[list["AllocationResult"]] = relationship(
        "AllocationResult", back_populates="run", cascade="all, delete-orphan"
    )


class AllocationResult(Base):
    __tablename__ = "allocation_results"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, index=True)
    run_id: Mapped[int] = mapped_column(
        Integer, ForeignKey("allocation_runs.id", ondelete="CASCADE"), nullable=False, index=True
    )
    zone_id: Mapped[int] = mapped_column(
        Integer, ForeignKey("zones.id", ondelete="CASCADE"), nullable=False
    )
    priority_level: Mapped[int] = mapped_column(Integer, nullable=False)
    predicted_demand: Mapped[float] = mapped_column(Float, nullable=False)
    min_essential_required: Mapped[float] = mapped_column(Float, nullable=False)
    allocated_liters: Mapped[float] = mapped_column(Float, nullable=False)
    unmet_demand: Mapped[float] = mapped_column(Float, nullable=False)
    allocation_pct: Mapped[float] = mapped_column(Float, nullable=False)
    proportional_allocated: Mapped[float] = mapped_column(Float, nullable=False)
    proportional_unmet: Mapped[float] = mapped_column(Float, nullable=False)
    proportional_pct: Mapped[float] = mapped_column(Float, nullable=False)

    run: Mapped["AllocationRun"] = relationship("AllocationRun", back_populates="results")
    zone: Mapped["Zone"] = relationship("Zone", back_populates="allocation_results")


class SimulationScenario(Base):
    __tablename__ = "simulation_scenarios"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, index=True)
    city_id: Mapped[int] = mapped_column(
        Integer, ForeignKey("cities.id", ondelete="CASCADE"), nullable=False, index=True
    )
    scenario_name: Mapped[str] = mapped_column(String(120), nullable=False)
    scenario_type: Mapped[str] = mapped_column(String(50), nullable=False)
    shortage_percent: Mapped[float] = mapped_column(Float, nullable=False, default=0.0)
    baseline_supply: Mapped[float] = mapped_column(Float, nullable=False)
    available_supply: Mapped[float] = mapped_column(Float, nullable=False)
    total_demand: Mapped[float] = mapped_column(Float, nullable=False)
    total_allocated: Mapped[float] = mapped_column(Float, nullable=False)
    total_unmet: Mapped[float] = mapped_column(Float, nullable=False)
    min_requirements_feasible: Mapped[bool] = mapped_column(Boolean, nullable=False)
    shortage_warning: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    weighted_unmet_optimized: Mapped[float] = mapped_column(Float, nullable=False)
    weighted_unmet_proportional: Mapped[float] = mapped_column(Float, nullable=False)
    improvement_percent: Mapped[float] = mapped_column(Float, nullable=False)
    zone_breakdown: Mapped[list] = mapped_column(JSON, nullable=False)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), nullable=False
    )

    city: Mapped["City"] = relationship("City", back_populates="simulations")
