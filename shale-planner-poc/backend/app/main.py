from __future__ import annotations

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from app.api.routes_health import router as health_router
from app.api.routes_layout_optimization import router as layout_optimization_router
from app.api.routes_leases import router as leases_router
from app.api.routes_ml import router as ml_router
from app.api.routes_optimization import router as optimization_router
from app.api.routes_scenarios import router as scenarios_router
from app.core.config import get_settings
from app.services.data_loader import DataRepository
from app.services.model_inference import ModelManager

settings = get_settings()

app = FastAPI(title=settings.app_name)
app.add_middleware(
    CORSMiddleware,
    allow_origins=list(settings.cors_origins),
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

repo = DataRepository(settings=settings)
repo.load_data()

model_manager = ModelManager(settings=settings, repo=repo)
model_manager.initialize()

app.state.settings = settings
app.state.repo = repo
app.state.model_manager = model_manager

app.include_router(health_router)
app.include_router(leases_router)
app.include_router(scenarios_router)
app.include_router(optimization_router)
app.include_router(layout_optimization_router)
app.include_router(ml_router)
