from __future__ import annotations

from fastapi import APIRouter, HTTPException, Request

from app.models.schemas import ScenarioRequest, ScenarioResponse
from app.services.data_loader import DataLoadError, DataRepository
from app.services.model_inference import ModelManager
from app.services.simulation import simulate_scenario

router = APIRouter(tags=["scenario"])


@router.post("/scenario/simulate", response_model=ScenarioResponse)
def post_simulate_scenario(payload: ScenarioRequest, request: Request) -> ScenarioResponse:
    repo: DataRepository = request.app.state.repo
    model_manager: ModelManager = request.app.state.model_manager

    try:
        result = simulate_scenario(
            repo,
            model_manager=model_manager,
            latitude=payload.new_well.latitude,
            longitude=payload.new_well.longitude,
            lateral_length_ft=payload.new_well.lateral_length_ft,
            interference_radius_m=payload.interference_radius_m,
            penalty_strength=payload.penalty_strength,
            months_forecast=payload.months_forecast,
        )
    except DataLoadError as exc:
        raise HTTPException(status_code=503, detail=str(exc)) from exc

    return ScenarioResponse(**result)
