from __future__ import annotations

from fastapi import APIRouter, HTTPException, Request

from app.models.schemas import (
    MlMetricsResponse,
    MlPredictPointRequest,
    MlPredictPointResponse,
    MlStatusResponse,
    MlTrainResponse,
)
from app.services.data_loader import DataLoadError
from app.services.model_inference import ModelManager

router = APIRouter(tags=["ml"])


@router.get("/ml/status", response_model=MlStatusResponse)
def get_ml_status(request: Request) -> MlStatusResponse:
    manager: ModelManager = request.app.state.model_manager
    status = manager.status()
    return MlStatusResponse(**status)


@router.post("/ml/train", response_model=MlTrainResponse)
def post_ml_train(request: Request) -> MlTrainResponse:
    manager: ModelManager = request.app.state.model_manager

    try:
        result = manager.train()
    except DataLoadError as exc:
        raise HTTPException(status_code=503, detail=str(exc)) from exc
    except ValueError as exc:
        raise HTTPException(status_code=422, detail=str(exc)) from exc

    metrics = manager.latest_metrics()
    if metrics is None:
        raise HTTPException(status_code=500, detail="Model trained but metrics payload is missing.")

    return MlTrainResponse(
        status=MlStatusResponse(**manager.status()),
        metrics=MlMetricsResponse(**metrics),
    )


@router.get("/ml/metrics", response_model=MlMetricsResponse)
def get_ml_metrics(request: Request) -> MlMetricsResponse:
    manager: ModelManager = request.app.state.model_manager
    metrics = manager.latest_metrics()

    if metrics is None:
        return MlMetricsResponse(notes="No metrics found yet. Train the model first.")

    return MlMetricsResponse(**metrics)


@router.post("/ml/predict-point", response_model=MlPredictPointResponse)
def post_predict_point(payload: MlPredictPointRequest, request: Request) -> MlPredictPointResponse:
    manager: ModelManager = request.app.state.model_manager

    if not manager.has_model:
        raise HTTPException(status_code=409, detail="ML model is not available. Train or load a model first.")

    try:
        pred = manager.predict_point(latitude=payload.latitude, longitude=payload.longitude)
    except DataLoadError as exc:
        raise HTTPException(status_code=503, detail=str(exc)) from exc

    return MlPredictPointResponse(
        predicted_12mo_oil=float(pred.predicted_12mo_oil),
        features_used=pred.features_used,
        model_info=pred.model_info,
    )
