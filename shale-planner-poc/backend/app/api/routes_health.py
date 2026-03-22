from __future__ import annotations

from fastapi import APIRouter, Request

from app.models.schemas import HealthResponse
from app.services.data_loader import DataRepository

router = APIRouter(tags=["health"])


@router.get("/health", response_model=HealthResponse)
def health(request: Request) -> HealthResponse:
    repo: DataRepository = request.app.state.repo
    data_loaded = repo.is_ready
    message = "OK" if data_loaded else (repo.load_error or "Data not loaded")
    return HealthResponse(status="ok", data_loaded=data_loaded, message=message)
