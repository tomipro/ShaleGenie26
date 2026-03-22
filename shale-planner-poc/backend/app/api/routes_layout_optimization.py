from __future__ import annotations

from fastapi import APIRouter, HTTPException, Request

from app.core.config import Settings
from app.models.schemas import LayoutOptimizationRequest, LayoutOptimizationResponse
from app.services.data_loader import DataLoadError, DataRepository
from app.services.layout_optimizer import optimize_multi_well_layout
from app.services.model_inference import ModelManager

router = APIRouter(tags=["layout-optimization"])


@router.post("/optimization/layout", response_model=LayoutOptimizationResponse)
def post_layout_optimization(payload: LayoutOptimizationRequest, request: Request) -> LayoutOptimizationResponse:
    repo: DataRepository = request.app.state.repo
    model_manager: ModelManager = request.app.state.model_manager
    settings: Settings = request.app.state.settings

    try:
        result = optimize_multi_well_layout(
            repo=repo,
            model_manager=model_manager,
            settings=settings,
            bbox=payload.bbox.model_dump(),
            num_new_wells=payload.num_new_wells,
            minimum_spacing_m=payload.minimum_spacing_m,
            interference_radius_m=payload.interference_radius_m,
            penalty_strength=payload.penalty_strength,
            months_forecast=payload.months_forecast,
            candidate_pool_size=payload.candidate_pool_size,
            lateral_length_ft=payload.lateral_length_ft,
        )
    except DataLoadError as exc:
        raise HTTPException(status_code=503, detail=str(exc)) from exc
    except ValueError as exc:
        raise HTTPException(status_code=422, detail=str(exc)) from exc

    return LayoutOptimizationResponse(**result)
