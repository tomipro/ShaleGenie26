from __future__ import annotations

from fastapi import APIRouter, HTTPException, Request

from app.core.config import Settings
from app.models.schemas import OptimizationRequest, OptimizationResponse
from app.services.data_loader import DataLoadError, DataRepository
from app.services.model_inference import ModelManager
from app.services.optimizer import suggest_best_point

router = APIRouter(tags=["optimization"])


@router.post("/optimization/suggest", response_model=OptimizationResponse)
def post_optimization(payload: OptimizationRequest, request: Request) -> OptimizationResponse:
    repo: DataRepository = request.app.state.repo
    model_manager: ModelManager = request.app.state.model_manager
    settings: Settings = request.app.state.settings

    try:
        result = suggest_best_point(
            repo,
            model_manager=model_manager,
            settings=settings,
            bbox=payload.bbox.model_dump(),
            interference_radius_m=payload.interference_radius_m,
            penalty_strength=payload.penalty_strength,
            months_forecast=payload.months_forecast,
            num_candidates=payload.num_candidates,
        )
    except DataLoadError as exc:
        raise HTTPException(status_code=503, detail=str(exc)) from exc
    except ValueError as exc:
        raise HTTPException(status_code=422, detail=str(exc)) from exc

    return OptimizationResponse(**result)
