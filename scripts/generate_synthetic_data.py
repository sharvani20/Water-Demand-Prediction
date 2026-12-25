#!/usr/bin/env python3
"""
Reproducible Synthetic Water Demand Dataset Generator
-----------------------------------------------------
WARNING: Generates SYNTHETIC data ONLY for software testing, academic demos,
and multi-city benchmarking. NOT real municipal water consumption or weather data.

Usage:
    python scripts/generate_synthetic_data.py --city "SynthMetro" --days 730 --seed 101
"""

import argparse
import csv
from datetime import date, timedelta
from pathlib import Path
import numpy as np


DEFAULT_ZONE_TEMPLATES = [
    ("Z01", "Hospital", 1200, 5, 220.0),     # L/person/day base
    ("Z02", "School", 2400, 4, 55.0),
    ("Z03", "Residential", 8500, 3, 125.0),
    ("Z04", "Residential", 6200, 3, 118.0),
    ("Z05", "Commercial", 3400, 2, 95.0),
    ("Z06", "Industrial", 1600, 1, 260.0),
]

CLIMATE_PROFILES = {
    "tropical": {"base_temp": 28.0, "temp_amp": 5.5, "rain_peak_month": 7, "rain_scale": 14.0},
    "temperate": {"base_temp": 16.0, "temp_amp": 11.0, "rain_peak_month": 4, "rain_scale": 7.5},
    "arid": {"base_temp": 30.0, "temp_amp": 9.5, "rain_peak_month": 1, "rain_scale": 2.2},
}


def generate_city_dataset(
    city_name: str,
    output_dir: Path,
    start_date: date,
    days: int,
    seed: int,
    climate: str = "tropical",
    population_scale: float = 1.0,
) -> tuple[Path, Path]:
    rng = np.random.default_rng(seed)
    profile = CLIMATE_PROFILES[climate]

    city_slug = city_name.lower().replace(" ", "_")
    out_dir = output_dir / city_slug
    out_dir.mkdir(parents=True, exist_ok=True)

    zones_path = out_dir / "zones.csv"
    cons_path = out_dir / "water_consumption.csv"
    readme_path = out_dir / "README.txt"

    zones = []
    for code, ztype, base_pop, priority, per_cap in DEFAULT_ZONE_TEMPLATES:
        pop = max(100, int(round(base_pop * population_scale * rng.uniform(0.88, 1.14))))
        zones.append((code, ztype, pop, priority, per_cap))

    # Write zones.csv
    with zones_path.open("w", newline="", encoding="utf-8") as f:
        writer = csv.writer(f)
        writer.writerow(["city", "zone_id", "zone_type", "population", "priority_level"])
        for code, ztype, pop, priority, _ in zones:
            writer.writerow([city_name, code, ztype, pop, priority])

    # Write water_consumption.csv
    with cons_path.open("w", newline="", encoding="utf-8") as f:
        writer = csv.writer(f)
        writer.writerow(
            ["city", "zone_id", "date", "consumption_liters", "temperature_c", "rainfall_mm"]
        )
        for day_idx in range(days):
            cur = start_date + timedelta(days=day_idx)
            doy = cur.timetuple().tm_yday
            is_weekend = cur.weekday() >= 5

            # Seasonal temperature model + daily noise
            seasonal_temp = profile["base_temp"] + profile["temp_amp"] * np.sin(
                2 * np.pi * (doy - 60) / 365.25
            )
            temp_c = round(float(seasonal_temp + rng.normal(0, 1.8)), 1)

            # Seasonal rainfall probability (exponential amounts on wet days)
            rain_phase = np.cos(2 * np.pi * (cur.month - profile["rain_peak_month"]) / 12.0)
            rain_prob = np.clip(0.12 + 0.25 * max(0.0, rain_phase), 0.03, 0.55)
            rainfall_mm = (
                round(float(rng.exponential(profile["rain_scale"])), 1)
                if rng.random() < rain_prob
                else 0.0
            )

            # Mild upward annual growth trend (2% per year)
            trend = 1.0 + 0.02 * (day_idx / 365.25)

            for code, ztype, pop, _, per_cap in zones:
                base_demand = pop * per_cap * trend
                # Temperature sensitivity (higher heat increases demand)
                temp_factor = 1.0 + 0.015 * (temp_c - profile["base_temp"])
                # Rainfall sensitivity (reduces outdoor/irrigation demand)
                rain_factor = max(0.82, 1.0 - 0.008 * rainfall_mm)
                # Weekend pattern depends on zone type
                if ztype == "School":
                    wk_factor = 0.62 if is_weekend else 1.0
                elif ztype == "Commercial":
                    wk_factor = 0.74 if is_weekend else 1.0
                elif ztype == "Industrial":
                    wk_factor = 0.80 if is_weekend else 1.0
                elif ztype == "Residential":
                    wk_factor = 1.06 if is_weekend else 1.0
                else:  # Hospital
                    wk_factor = 0.98 if is_weekend else 1.0

                noise = rng.normal(1.0, 0.038)
                consumption = max(
                    100.0,
                    round(base_demand * temp_factor * rain_factor * wk_factor * noise),
                )
                writer.writerow([city_name, code, cur.isoformat(), int(consumption), temp_c, rainfall_mm])

    readme_path.write_text(
        f"SYNTHETIC DEMO DATA ONLY — NOT REAL MUNICIPAL DATA.\n"
        f"City: {city_name}\n"
        f"Climate profile: {climate}\n"
        f"Seed: {seed}\n"
        f"Date range: {start_date.isoformat()} for {days} days ({len(zones)} zones, {days * len(zones)} rows)\n"
        f"Generated by scripts/generate_synthetic_data.py\n",
        encoding="utf-8",
    )
    return zones_path, cons_path


def main():
    parser = argparse.ArgumentParser(
        description="Generate reproducible SYNTHETIC water demand CSV datasets for any city."
    )
    parser.add_argument("--city", required=True, help="Synthetic city name (e.g., SynthMetro)")
    parser.add_argument("--days", type=int, default=730, help="Number of historical days")
    parser.add_argument(
        "--start-date",
        default="2024-01-01",
        help="Start date in YYYY-MM-DD format",
    )
    parser.add_argument("--seed", type=int, default=42, help="Random seed for reproducibility")
    parser.add_argument(
        "--climate",
        choices=list(CLIMATE_PROFILES.keys()),
        default="tropical",
        help="Climate pattern for weather simulation",
    )
    parser.add_argument(
        "--population-scale",
        type=float,
        default=1.0,
        help="Multiplier for zone population sizes",
    )
    parser.add_argument(
        "--output-dir",
        default="data/generated",
        help="Base output directory for generated CSVs",
    )
    args = parser.parse_args()

    start = date.fromisoformat(args.start_date)
    zones_path, cons_path = generate_city_dataset(
        city_name=args.city,
        output_dir=Path(args.output_dir),
        start_date=start,
        days=args.days,
        seed=args.seed,
        climate=args.climate,
        population_scale=args.population_scale,
    )
    print(f"[SYNTHETIC DATA] Generated zones CSV:       {zones_path}")
    print(f"[SYNTHETIC DATA] Generated consumption CSV: {cons_path}")


if __name__ == "__main__":
    main()
