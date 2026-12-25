from contextlib import asynccontextmanager
import logging

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from app.config import settings
from app.database import init_db
from app.routers import (
    allocations,
    cities,
    datasets,
    forecasts,
    models,
    overview,
    reports,
    simulations,
    zones,
)

logger = logging.getLogger(__name__)


@asynccontextmanager
async def lifespan(app: FastAPI):
    if settings.AUTO_CREATE_TABLES:
        try:
            init_db()
            logger.info("Database tables verified/created successfully.")
        except Exception as exc:
            logger.warning("Could not initialize DB tables on startup: %s", exc)
    yield


app = FastAPI(
    title="AI-Based Water Demand Prediction & Priority-Aware Allocation API",
    description=(
        "Configurable multi-city backend for water dataset validation, ML demand forecasting "
        "(Baseline, Random Forest, XGBoost), SciPy LP priority-aware water allocation, "
        "shortage scenario simulation, and CSV reporting."
    ),
    version="1.0.0",
    lifespan=lifespan,
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=settings.cors_origins_list,
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

app.include_router(overview.router)
app.include_router(cities.router)
app.include_router(zones.router)
app.include_router(datasets.router)
app.include_router(models.router)
app.include_router(forecasts.router)
app.include_router(allocations.router)
app.include_router(simulations.router)
app.include_router(reports.router)


@app.get("/api/health", tags=["Health"])
def health_check():
    return {"status": "ok", "service": "water-allocation-api"}
