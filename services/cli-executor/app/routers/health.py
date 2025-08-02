"""Health check router for CLI Executor."""

import os
import platform
from fastapi import APIRouter
from pydantic import BaseModel

from ..config import get_settings
from ..logging_config import log_operation_context
import structlog

logger = structlog.get_logger()
router = APIRouter()
settings = get_settings()


class HealthResponse(BaseModel):
    """Health check response model."""
    status: str
    service: str
    node_id: str
    cephfs_path: str
    environment: str
    cephfs_accessible: bool
    cephfs_writable: bool


class SystemInfoResponse(BaseModel):
    """System information response model (development only)."""
    platform: str
    python_version: str
    node_id: str
    cephfs_path: str
    settings: dict


@router.get("/health", response_model=HealthResponse)
async def health_check():
    """
    Health check endpoint with detailed status.
    
    Returns system status including CephFS accessibility.
    """
    # Check CephFS path accessibility
    cephfs_accessible = os.path.exists(settings.cephfs_path)
    cephfs_writable = cephfs_accessible and os.access(settings.cephfs_path, os.W_OK)
    
    logger.debug(
        "Health check performed",
        **log_operation_context(
            "health_check",
            cephfs_accessible=cephfs_accessible,
            cephfs_writable=cephfs_writable
        )
    )
    
    return HealthResponse(
        status="healthy",
        service="cli-executor",
        node_id=settings.node_id,
        cephfs_path=settings.cephfs_path,
        environment=settings.environment,
        cephfs_accessible=cephfs_accessible,
        cephfs_writable=cephfs_writable
    )


# System information endpoint (development only)
if settings.is_development:
    @router.get("/system/info", response_model=SystemInfoResponse)
    async def get_system_info():
        """Get detailed system information (development only)."""
        
        logger.debug(
            "System info requested",
            **log_operation_context("system_info")
        )
        
        return SystemInfoResponse(
            platform=platform.platform(),
            python_version=platform.python_version(),
            node_id=settings.node_id,
            cephfs_path=settings.cephfs_path,
            settings={
                "environment": settings.environment,
                "debug": settings.debug,
                "log_level": settings.log_level,
                "use_sudo": settings.use_sudo,
                "allocation_timeout": settings.allocation_timeout,
                "cleanup_timeout": settings.cleanup_timeout,
                "usage_timeout": settings.usage_timeout
            }
        )