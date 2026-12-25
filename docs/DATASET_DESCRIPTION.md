# Dataset Description & Synthetic Data Disclaimer

> **IMPORTANT:** All initial datasets included in this project are **SYNTHETIC DEMONSTRATION DATA ONLY**. They are **NOT** measured municipal water consumption, unmet demand, or real weather observations.

## 1. Provided Synthetic Dataset (`data/provided/`)

- **`zones.csv`** — 5 zones in `DemoCity`:
  - `Z01`: Residential, population 5,200, priority 2
  - `Z02`: Hospital, population 800, priority 5
  - `Z03`: Commercial, population 2,600, priority 2
  - `Z04`: Residential, population 7,400, priority 2
  - `Z05`: School, population 1,800, priority 4
  *(Administrators can update `Z01`/`Z04` priorities to 3—or any value 1–5—directly from the Zone Management page.)*
- **`water_consumption.csv`** — 1,096 days (`2023-01-01` to `2025-12-31`), 5 zones, **5,480 rows**, 0 missing values, 0 duplicates.

## 2. Generated Additional Synthetic City (`data/generated/synthmetro/`)

Generated reproducibly via `scripts/generate_synthetic_data.py`:
- City: `SynthMetro` (tropical climate profile, 6 zones spanning Hospital, School, Residential, Commercial, Industrial, 730 days, seed `101`).

## 3. Generating Custom Synthetic Cities

```bash
python scripts/generate_synthetic_data.py \
  --city "HarborView" \
  --days 730 \
  --start-date 2024-01-01 \
  --seed 202 \
  --climate temperate \
  --population-scale 1.25
```

Outputs `data/generated/harborview/zones.csv`, `water_consumption.csv`, and a `README.txt` labeling the dataset as synthetic.

## Required CSV Schemas

- **Historical consumption:** `city, zone_id, date, consumption_liters, temperature_c, rainfall_mm`
- **Zone metadata:** `city, zone_id, zone_type, population, priority_level`
