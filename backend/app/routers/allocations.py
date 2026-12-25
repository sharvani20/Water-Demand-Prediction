from datetime import date

from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy import func
from sqlalchemy.orm import Session

from app.database import get_db
from app.models import AllocationResult, AllocationRun, City, Forecast, HistoricalConsumption, Zone
from app.schemas import AllocationRequest, AllocationRunRead, AllocationZoneOutput
from app.services.optimizer import optimize_water_allocation

router = APIRouter(prefix="/api/allocations", tags=["Allocations"])


def resolve_zone_demands(
    db: Session,
    city: City,
    use_latest_forecast: bool = True,
    zone_overrides: list | None = None,
) -> tuple[list[dict], date | None]:
    zones = (
        db.query(Zone)
        .filter(Zone.city_id == city.id)
        .order_by(Zone.priority_level.desc(), Zone.zone_code.asc())
        .all()
    )
    if not zones:
        raise HTTPException(
            status_code=400,
            detail=f"City '{city.name}' has no registered zones.",
        )

    override_map = {o.zone_id: o for o in (zone_overrides or [])}
    target_date: date | None = None
    zones_input: list[dict] = []

    for z in zones:
        ov = override_map.get(z.id)
        demand: float | None = None
        if ov and ov.predicted_demand is not None:
            demand = float(ov.predicted_demand)
        elif use_latest_forecast:
            fc = (
                db.query(Forecast)
                .filter(Forecast.zone_id == z.id, Forecast.horizon_days == 1)
                .order_by(Forecast.created_at.desc(), Forecast.forecast_date.desc())
                .first()
            )
            if fc:
                demand = float(fc.predicted_liters)
                if target_date is None:
                    target_date = fc.forecast_date

        if demand is None:
            # Transparent fallback: 7-day recent historical average if no forecast exists yet
            recent = (
                db.query(HistoricalConsumption.consumption_liters)
                .filter(HistoricalConsumption.zone_id == z.id)
                .order_by(HistoricalConsumption.date.desc())
                .limit(7)
                .all()
            )
            if recent:
                demand = sum(float(r[0]) for r in recent) / len(recent)
            else:
                demand = 0.0

        priority = ov.priority_level if (ov and ov.priority_level is not None) else z.priority_level
        if ov and ov.min_essential_liters is not None:
            min_req = float(ov.min_essential_liters)
        elif z.min_essential_liters is not None:
            min_req = float(z.min_essential_liters)
        else:
            min_req = demand * float(z.min_essential_ratio)

        zones_input.append(
            {
                "zone_id": z.id,
                "zone_code": z.zone_code,
                "zone_type": z.zone_type,
                "population": z.population,
                "priority_level": priority,
                "predicted_demand": round(demand, 2),
                "min_essential_required": round(min(min_req, demand), 2),
            }
        )

    return zones_input, target_date


@router.get("/baseline-demands")
def get_baseline_demands(city_id: int = Query(...), db: Session = Depends(get_db)):
    city = db.query(City).filter(City.id == city_id).first()
    if not city:
        raise HTTPException(status_code=404, detail="City not found.")
    zones_input, target_date = resolve_zone_demands(db, city, use_latest_forecast=True)
    total_demand = sum(z["predicted_demand"] for z in zones_input)
    return {
        "city_id": city.id,
        "city_name": city.name,
        "target_date": target_date.isoformat() if target_date else None,
        "total_predicted_demand": round(total_demand, 2),
        "zones": zones_input,
    }


@router.post("/optimize", response_model=AllocationRunRead)
def run_optimization(payload: AllocationRequest, db: Session = Depends(get_db)):
    city = db.query(City).filter(City.id == payload.city_id).first()
    if not city:
        raise HTTPException(status_code=404, detail="City not found.")

    zones_input, inferred_date = resolve_zone_demands(
        db=db,
        city=city,
        use_latest_forecast=payload.use_latest_forecast,
        zone_overrides=payload.zone_overrides,
    )
    target_date = payload.target_date or inferred_date

    opt = optimize_water_allocation(
        zones_input=zones_input,
        total_available_supply=payload.total_available_supply,
    )

    run_id = None
    created_at = None
    if payload.save_result:
        run = AllocationRun(
            city_id=city.id,
            label=payload.label,
            target_date=target_date,
            total_available_supply=opt["total_available_supply"],
            total_predicted_demand=opt["total_predicted_demand"],
            total_allocated=opt["total_allocated"],
            total_unmet_demand=opt["total_unmet_demand"],
            remaining_supply=opt["remaining_supply"],
            min_requirements_feasible=opt["min_requirements_feasible"],
            solver_status=opt["solver_status"],
            shortage_warning=opt["shortage_warning"],
            weighted_unmet_optimized=opt["weighted_unmet_optimized"],
            weighted_unmet_proportional=opt["weighted_unmet_proportional"],
            improvement_percent=opt["improvement_percent"],
        )
        db.add(run)
        db.flush()
        for r in opt["results"]:
            db.add(
                AllocationResult(
                    run_id=run.id,
                    zone_id=r["zone_id"],
                    priority_level=r["priority_level"],
                    predicted_demand=r["predicted_demand"],
                    min_essential_required=r["min_essential_required"],
                    allocated_liters=r["allocated_liters"],
                    unmet_demand=r["unmet_demand"],
                    allocation_pct=r["allocation_pct"],
                    proportional_allocated=r["proportional_allocated"],
                    proportional_unmet=r["proportional_unmet"],
                    proportional_pct=r["proportional_pct"],
                )
            )
        db.commit()
        db.refresh(run)
        run_id = run.id
        created_at = run.created_at

    return AllocationRunRead(
        id=run_id,
        city_id=city.id,
        city_name=city.name,
        label=payload.label,
        target_date=target_date,
        created_at=created_at,
        total_available_supply=opt["total_available_supply"],
        total_predicted_demand=opt["total_predicted_demand"],
        total_allocated=opt["total_allocated"],
        total_unmet_demand=opt["total_unmet_demand"],
        remaining_supply=opt["remaining_supply"],
        min_requirements_feasible=opt["min_requirements_feasible"],
        solver_status=opt["solver_status"],
        shortage_warning=opt["shortage_warning"],
        weighted_unmet_optimized=opt["weighted_unmet_optimized"],
        weighted_unmet_proportional=opt["weighted_unmet_proportional"],
        improvement_percent=opt["improvement_percent"],
        results=[AllocationZoneOutput(**r) for r in opt["results"]],
    )


@router.get("", response_model=list[AllocationRunRead])
def list_allocation_runs(
    city_id: int = Query(...),
    limit: int = Query(default=20, ge=1, le=100),
    db: Session = Depends(get_db),
):
    runs = (
        db.query(AllocationRun)
        .filter(AllocationRun.city_id == city_id)
        .order_by(AllocationRun.created_at.desc())
        .limit(limit)
        .all()
    )
    out: list[AllocationRunRead] = []
    for run in runs:
        res_rows = (
            db.query(AllocationResult, Zone.zone_code, Zone.zone_type, Zone.population)
            .join(Zone, AllocationResult.zone_id == Zone.id)
            .filter(AllocationResult.run_id == run.id)
            .order_by(AllocationResult.priority_level.desc(), Zone.zone_code.asc())
            .all()
        )
        out.append(
            AllocationRunRead(
                id=run.id,
                city_id=run.city_id,
                city_name=run.city.name if run.city else None,
                label=run.label,
                target_date=run.target_date,
                total_available_supply=run.total_available_supply,
                total_predicted_demand=run.total_predicted_demand,
                total_allocated=run.total_allocated,
                total_unmet_demand=run.total_unmet_demand,
                remaining_supply=run.remaining_supply,
                min_requirements_feasible=run.min_requirements_feasible,
                solver_status=run.solver_status,
                shortage_warning=run.shortage_warning,
                weighted_unmet_optimized=run.weighted_unmet_optimized,
                weighted_unmet_proportional=run.weighted_unmet_proportional,
                improvement_percent=run.improvement_percent,
                created_at=run.created_at,
                results=[
                    AllocationZoneOutput(
                        zone_id=r.AllocationResult.zone_id,
                        zone_code=r.zone_code,
                        zone_type=r.zone_type,
                        population=r.population,
                        priority_level=r.AllocationResult.priority_level,
                        predicted_demand=r.AllocationResult.predicted_demand,
                        min_essential_required=r.AllocationResult.min_essential_required,
                        allocated_liters=r.AllocationResult.allocated_liters,
                        unmet_demand=r.AllocationResult.unmet_demand,
                        allocation_pct=r.AllocationResult.allocation_pct,
                        proportional_allocated=r.AllocationResult.proportional_allocated,
                        proportional_unmet=r.AllocationResult.proportional_unmet,
                        proportional_pct=r.AllocationResult.proportional_pct,
                    )
                    for r in res_rows
                ],
            )
        )
    return out
