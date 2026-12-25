from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent.parent


def test_full_multi_city_workflow(client):
    # 1. Health check
    assert client.get("/api/health").status_code == 200

    # 2. Upload DemoCity zones and historical consumption CSVs
    zones_bytes = (ROOT / "data" / "provided" / "zones.csv").read_bytes()
    r = client.post(
        "/api/datasets/upload-zones",
        files={"file": ("zones.csv", zones_bytes, "text/csv")},
        data={"is_synthetic": "true"},
    )
    assert r.status_code == 200
    assert r.json()["inserted_rows"] == 5

    cons_bytes = (ROOT / "data" / "provided" / "water_consumption.csv").read_bytes()
    r = client.post(
        "/api/datasets/upload-consumption",
        files={"file": ("water_consumption.csv", cons_bytes, "text/csv")},
        data={"is_synthetic": "true"},
    )
    assert r.status_code == 200
    assert r.json()["inserted_rows"] == 5480

    # 3. Upload second synthetic city (multi-city support)
    synth_zones = (ROOT / "data" / "generated" / "synthmetro" / "zones.csv").read_bytes()
    r = client.post(
        "/api/datasets/upload-zones",
        files={"file": ("zones.csv", synth_zones, "text/csv")},
        data={"is_synthetic": "true"},
    )
    assert r.status_code == 200

    cities = client.get("/api/cities").json()
    assert len(cities) == 2
    demo_city = next(c for c in cities if c["name"] == "DemoCity")

    # 4. Update a zone priority via API
    zones = client.get(f"/api/zones?city_id={demo_city['id']}").json()
    z01 = next(z for z in zones if z["zone_code"] == "Z01")
    patch_res = client.patch(f"/api/zones/{z01['id']}/priority", json={"priority_level": 3})
    assert patch_res.status_code == 200
    assert patch_res.json()["priority_level"] == 3

    # 5. Train ML models (chronological split)
    train_res = client.post(
        "/api/models/train",
        json={"city_id": demo_city["id"], "train_ratio": 0.70, "val_ratio": 0.15},
    )
    assert train_res.status_code == 200
    assert train_res.json()["selected_model"] in {
        "Baseline (7-Day Avg)",
        "Random Forest",
        "XGBoost",
    }
    assert len(train_res.json()["evaluations"]) == 3

    # 6. Generate next-day and 7-day forecasts
    fc1 = client.post(
        "/api/forecasts/next-day",
        json={"city_id": demo_city["id"], "temperature_c": 26.0, "rainfall_mm": 0.0},
    )
    assert fc1.status_code == 200
    assert len(fc1.json()) == 5

    fc7 = client.post(
        "/api/forecasts/next-7-days",
        json={"city_id": demo_city["id"], "zone_id": z01["id"]},
    )
    assert fc7.status_code == 200
    assert len(fc7.json()) == 7

    # 7. Optimize allocation with shortage
    total_pred = sum(item["predicted_liters"] for item in fc1.json())
    opt_res = client.post(
        "/api/allocations/optimize",
        json={
            "city_id": demo_city["id"],
            "total_available_supply": total_pred * 0.75,
            "label": "Test 25% Shortage",
            "use_latest_forecast": True,
        },
    )
    assert opt_res.status_code == 200
    opt = opt_res.json()
    assert opt["total_allocated"] <= total_pred * 0.75 + 1.0
    assert opt["shortage_warning"] is not None

    # 8. Run scenario simulation
    sim_res = client.post(
        "/api/simulations/run",
        json={
            "city_id": demo_city["id"],
            "baseline_supply": total_pred,
            "custom_supply": total_pred * 0.35,
            "include_standard_scenarios": True,
        },
    )
    assert sim_res.status_code == 200
    assert len(sim_res.json()) == 5

    # 9. Overview endpoint returns populated metrics
    ov = client.get(f"/api/overview?city_id={demo_city['id']}")
    assert ov.status_code == 200
    assert ov.json()["zones_count"] == 5
    assert ov.json()["consumption_records"] == 5480
    assert ov.json()["latest_model"] is not None

    # 10. All 4 CSV report downloads return valid CSV headers
    for ep in [
        "forecast.csv",
        "allocation.csv",
        "model-performance.csv",
        "scenarios.csv",
    ]:
        rep = client.get(f"/api/reports/{ep}?city_id={demo_city['id']}")
        assert rep.status_code == 200
        assert "text/csv" in rep.headers["content-type"]
        assert len(rep.text.strip().splitlines()) >= 2
