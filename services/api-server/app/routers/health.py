"""Health check router for API Server."""

from fastapi import APIRouter
from pydantic import BaseModel

from ..config import get_settings
import structlog

logger = structlog.get_logger()
router = APIRouter()
settings = get_settings()


class HealthResponse(BaseModel):
    """Health check response model."""
    status: str
    service: str
    environment: str
    version: str


@router.get("/health", response_model=HealthResponse)
async def health_check():
    """Health check endpoint with service status."""
    return HealthResponse(
        status="healthy",
        service="api-server",
        environment=settings.environment,
        version="1.0.0"
    )