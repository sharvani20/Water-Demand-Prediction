from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy.orm import Session

from app.database import get_db
from app.models import City, SimulationScenario
from app.routers.allocations import resolve_zone_demands
from app.schemas import SimulationRequest, SimulationScenarioRead
from app.services.optimizer import optimize_water_allocation

router = APIRouter(prefix="/api/simulations", tags=["Simulations"])


@router.post("/run", response_model=list[SimulationScenarioRead])
def run_simulations(payload: SimulationRequest, db: Session = Depends(get_db)):
    city = db.query(City).filter(City.id == payload.city_id).first()
    if not city:
        raise HTTPException(status_code=404, detail="City not found.")

    zones_input, _ = resolve_zone_demands(db, city, use_latest_forecast=True)
    total_demand = sum(z["predicted_demand"] for z in zones_input)
    baseline_supply = (
        float(payload.baseline_supply)
        if payload.baseline_supply is not None
        else total_demand
    )

    specs: list[tuple[str, str, float, float]] = []
    if payload.include_standard_scenarios:
        specs.extend(
            [
                ("Normal Supply (100%)", "normal", 0.0, baseline_supply),
                ("10% Water Shortage", "shortage_10", 10.0, baseline_supply * 0.90),
                ("25% Water Shortage", "shortage_25", 25.0, baseline_supply * 0.75),
                ("50% Water Shortage", "shortage_50", 50.0, baseline_supply * 0.50),
            ]
        )

    if payload.custom_supply is not None:
        custom_val = float(payload.custom_supply)
        shortage_pct = (
            max(0.0, (1.0 - custom_val / baseline_supply) * 100.0)
            if baseline_supply > 0
            else 0.0
        )
        label = payload.scenario_label or f"Custom Supply ({custom_val:,.0f} L)"
        specs.append((label, "custom", round(shortage_pct, 2), custom_val))

    if not specs:
        raise HTTPException(
            status_code=400,
            detail="Enable standard scenarios or provide a custom supply value.",
        )

    saved: list[SimulationScenario] = []
    for name, s_type, shortage_pct, supply in specs:
        opt = optimize_water_allocation(zones_input, supply)
        rec = SimulationScenario(
            city_id=city.id,
            scenario_name=name,
            scenario_type=s_type,
            shortage_percent=shortage_pct,
            baseline_supply=round(baseline_supply, 2),
            available_supply=opt["total_available_supply"],
            total_demand=opt["total_predicted_demand"],
            total_allocated=opt["total_allocated"],
            total_unmet=opt["total_unmet_demand"],
            min_requirements_feasible=opt["min_requirements_feasible"],
            shortage_warning=opt["shortage_warning"],
            weighted_unmet_optimized=opt["weighted_unmet_optimized"],
            weighted_unmet_proportional=opt["weighted_unmet_proportional"],
            improvement_percent=opt["improvement_percent"],
            zone_breakdown=opt["results"],
        )
        if payload.save_results:
            db.add(rec)
        saved.append(rec)

    if payload.save_results:
        db.commit()
        for s in saved:
            db.refresh(s)
    else:
        from datetime import datetime, timezone

        for idx, s in enumerate(saved, start=1):
            s.id = -idx
            s.created_at = datetime.now(timezone.utc)

    return saved


@router.get("", response_model=list[SimulationScenarioRead])
def list_simulations(
    city_id: int = Query(...),
    limit: int = Query(default=40, ge=1, le=200),
    db: Session = Depends(get_db),
):
    return (
        db.query(SimulationScenario)
        .filter(SimulationScenario.city_id == city_id)
        .order_by(SimulationScenario.created_at.desc(), SimulationScenario.shortage_percent.asc())
        .limit(limit)
        .all()
    )
