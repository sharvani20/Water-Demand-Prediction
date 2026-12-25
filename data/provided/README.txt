SYNTHETIC DEMO DATA ONLY. Not measured city water demand or weather.
water_consumption.csv: 1096 days (2023-01-01 through 2025-12-31), 5 zones, 5480 rows.
zones.csv: static zone metadata; priority 5 highest, 1 lowest.
Consumption is simulated, not unmet demand. No real city data. Supply is entered separately at allocation time.
Use chronological splits, train per city, and forecast using only features available at prediction time. Future weather must be supplied as forecast or assumed.
