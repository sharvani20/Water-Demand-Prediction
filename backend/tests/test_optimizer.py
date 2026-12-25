from app.services.optimizer import optimize_water_allocation


def _sample_zones():
    return [
        {
            "zone_id": 1,
            "zone_code": "HOSP",
            "zone_type": "Hospital",
            "population": 800,
            "priority_level": 5,
            "predicted_demand": 200_000,
            "min_essential_required": 160_000,
        },
        {
            "zone_id": 2,
            "zone_code": "SCHL",
            "zone_type": "School",
            "population": 1500,
            "priority_level": 4,
            "predicted_demand": 100_000,
            "min_essential_required": 50_000,
        },
        {
            "zone_id": 3,
            "zone_code": "RES",
            "zone_type": "Residential",
            "population": 5000,
            "priority_level": 3,
            "predicted_demand": 500_000,
            "min_essential_required": 250_000,
        },
        {
            "zone_id": 4,
            "zone_code": "IND",
            "zone_type": "Industrial",
            "population": 1000,
            "priority_level": 1,
            "predicted_demand": 200_000,
            "min_essential_required": 20_000,
        },
    ]


def test_sufficient_supply_satisfies_all_demand():
    res = optimize_water_allocation(_sample_zones(), total_available_supply=1_200_000)
    assert res["min_requirements_feasible"] is True
    assert res["shortage_warning"] is None
    assert res["total_unmet_demand"] == 0
    assert res["remaining_supply"] == 200_000
    assert all(r["allocation_pct"] == 100.0 for r in res["results"])


def test_deficit_respects_constraints_and_beats_proportional():
    # Total demand = 1,000,000; sum(min) = 480,000; supply = 650,000 (feasible deficit)
    res = optimize_water_allocation(_sample_zones(), total_available_supply=650_000)
    assert res["min_requirements_feasible"] is True
    assert res["solver_status"] == "optimal"
    assert res["shortage_warning"] is not None
    assert res["total_allocated"] <= 650_000.01
    for r in res["results"]:
        assert r["allocated_liters"] <= r["predicted_demand"] + 1e-6
        assert r["allocated_liters"] >= r["min_essential_required"] - 1e-6

    by_code = {r["zone_code"]: r for r in res["results"]}
    assert by_code["HOSP"]["allocation_pct"] == 100.0
    assert by_code["SCHL"]["allocation_pct"] == 100.0
    assert by_code["HOSP"]["allocated_liters"] > by_code["HOSP"]["proportional_allocated"]
    assert res["improvement_percent"] > 0


def test_insufficient_supply_for_minimums_emits_explicit_warning():
    # Sum(min) = 480,000; supply = 200,000 (< sum(min))
    res = optimize_water_allocation(_sample_zones(), total_available_supply=200_000)
    assert res["min_requirements_feasible"] is False
    assert res["solver_status"] == "priority_shortage_fallback"
    assert "SHORTAGE WARNING" in res["shortage_warning"]
    assert res["total_allocated"] <= 200_000.01

    by_code = {r["zone_code"]: r for r in res["results"]}
    # Hospital (P5, min 160k) must get its full minimum 160k before School (P4, gets remaining 40k)
    assert by_code["HOSP"]["allocated_liters"] == 160_000.0
    assert by_code["SCHL"]["allocated_liters"] == 40_000.0
    assert by_code["RES"]["allocated_liters"] == 0.0
    assert by_code["IND"]["allocated_liters"] == 0.0


def test_zero_water_supply():
    res = optimize_water_allocation(_sample_zones(), total_available_supply=0)
    assert res["min_requirements_feasible"] is False
    assert res["solver_status"] == "zero_supply_shortage"
    assert res["shortage_warning"] is not None
    assert res["total_allocated"] == 0
    assert res["total_unmet_demand"] == 1_000_000
    assert all(r["allocated_liters"] == 0 for r in res["results"])


def test_changing_zone_priorities_changes_allocation():
    zones_default = _sample_zones()
    zones_swapped = _sample_zones()
    # Promote Industrial to P5 and drop Hospital to P1
    zones_swapped[0]["priority_level"] = 1
    zones_swapped[0]["min_essential_required"] = 20_000
    zones_swapped[3]["priority_level"] = 5
    zones_swapped[3]["min_essential_required"] = 160_000

    res_a = optimize_water_allocation(zones_default, total_available_supply=600_000)
    res_b = optimize_water_allocation(zones_swapped, total_available_supply=600_000)

    a_ind = next(r for r in res_a["results"] if r["zone_code"] == "IND")
    b_ind = next(r for r in res_b["results"] if r["zone_code"] == "IND")
    assert b_ind["allocated_liters"] > a_ind["allocated_liters"]
