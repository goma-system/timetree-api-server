#!/usr/bin/env python3

"""
Time Machine Storage API Server

Unprivileged FastAPI service that handles user requests and delegates
storage operations to CLI executor services via HTTP.
"""

import os
import sys
import asyncio
from contextlib import asynccontextmanager
from datetime import datetime
from typing import Optional, AsyncGenerator
from fastapi import FastAPI, HTTPException, Depends, status
from fastapi.middleware.cors import CORSMiddleware

# Configuration and logging
from .config import get_settings
from .logging_config import configure_logging

# Common models from shared package
from timemachine_common import (
    StorageAllocationRequest, 
    StorageAllocationResponse,
    StorageUsageResponse,
    StorageInfoResponse,
    TaskStatusResponse,
)

# Internal libraries
from .lib.firestore_client import FirestoreClient
from .lib.node_selector import StaticNodeSelector
from .auth import get_current_user
from .exceptions import StorageCapacityException, storage_exception_handler, StorageAPIException
from .storage import StorageService

# Initialize configuration and logging
settings = get_settings()
logger = configure_logging()

# Global state with proper typing
firestore_client: Optional[FirestoreClient] = None
node_selector: Optional[StaticNodeSelector] = None
storage_service: Optional[StorageService] = None

@asynccontextmanager
async def lifespan(app: FastAPI) -> AsyncGenerator[None, None]:
    """FastAPI lifespan manager for startup/shutdown with proper error handling."""
    global firestore_client, node_selector, storage_service
    
    # Startup
    logger.info("Starting Time Machine Storage API Server")
    
    try:
        # Initialize Firestore client
        firestore_client = FirestoreClient()
        await firestore_client.initialize()
        
        # Initialize node selector
        node_selector = StaticNodeSelector()
        
        # Initialize storage service
        storage_service = StorageService(node_selector, firestore_client)
        
        logger.info("API Server initialized successfully")
        
        yield
        
    except Exception as e:
        logger.error("Failed to initialize API Server", error=str(e), exc_info=True)
        raise
    finally:
        # Shutdown
        logger.info("Shutting down API Server")
        
        # Close storage service HTTP session
        if storage_service:
            try:
                await storage_service.close()
            except Exception as e:
                logger.error("Error during storage service shutdown", error=str(e))
                
        # Close Firestore client
        if firestore_client:
            try:
                await firestore_client.close()
            except Exception as e:
                logger.error("Error during Firestore client shutdown", error=str(e))

# Create FastAPI app with comprehensive configuration
app = FastAPI(
    title="Time Machine Storage API",
    description="Storage allocation service for Time Machine backups",
    version="1.0.0",
    lifespan=lifespan,
    docs_url="/docs" if settings.show_docs else None,
    redoc_url="/redoc" if settings.show_docs else None,
    debug=settings.debug
)

# Add CORS middleware with settings-based configuration
app.add_middleware(
    CORSMiddleware,
    allow_origins=settings.cors_origins,
    allow_credentials=settings.cors_allow_credentials,
    allow_methods=settings.cors_allow_methods,
    allow_headers=settings.cors_allow_headers
)

# Add exception handlers
@app.exception_handler(StorageAPIException)
async def storage_api_exception_handler(request, exc: StorageAPIException):
    """Handle custom storage API exceptions."""
    logger.error(
        "Storage API exception",
        exception_type=type(exc).__name__,
        message=exc.message,
        path=request.url.path
    )
    return storage_exception_handler(exc)

@app.exception_handler(Exception)
async def general_exception_handler(request, exc: Exception):
    """Handle unexpected exceptions with proper logging."""
    logger.error(
        "Unexpected exception",
        exception_type=type(exc).__name__,
        message=str(exc),
        path=request.url.path,
        exc_info=True
    )
    return HTTPException(status_code=500, detail="Internal server error")

@app.get("/health")
async def health_check():
    """Health check endpoint"""
    return {"status": "healthy", "service": "api-server"}

@app.post("/api/v1/storage/allocate", response_model=StorageAllocationResponse)
async def allocate_storage(
    request: StorageAllocationRequest,
    user_info = Depends(get_current_user)
):
    """
    Allocate storage for a user.
    
    This endpoint:
    1. Validates the user and request
    2. Assigns a node using consistent hashing
    3. Makes HTTP request to CLI executor to perform allocation
    4. Returns SMB connection details
    """
    user_id = user_info.uid
    
    try:
        # Use storage service to handle allocation
        allocation_result = await storage_service.allocate_storage(
            user_id=user_id,
            quota_bytes=request.quota_bytes,
            password=request.password
        )
        
        # Convert AllocationResult to API response format
        return StorageAllocationResponse(
            smb_endpoint=f"smb://{allocation_result.node_id}/{user_id}",
            username=user_id,
            quota_bytes=allocation_result.quota_bytes,
            created_at=allocation_result.created_at,
            task_id=f"alloc_{user_id}_{int(datetime.now().timestamp())}"
        )
        
    except StorageCapacityException as e:
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail=str(e)
        )
    except Exception as e:
        logger.error("Storage allocation failed", user_id=user_id, error=str(e))
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Internal server error during storage allocation"
        )

@app.get("/api/v1/storage/info", response_model=StorageInfoResponse)
async def get_storage_info(user_info = Depends(get_current_user)):
    """Get storage information for the current user"""
    user_id = user_info.uid
    
    try:
        storage_info = await storage_service.get_storage_info(user_id)
        return StorageInfoResponse(
            smb_endpoint=storage_info.smb_endpoint,
            username=storage_info.username,
            node_id=storage_info.node_id,
            status=storage_info.status,
            allocated_at=storage_info.allocated_at,
            display_name=storage_info.display_name,
            subscription_id=storage_info.subscription_id,
            data_retention_end_date=storage_info.data_retention_end_date
        )
        
    except Exception as e:
        logger.error("Failed to get storage info", user_id=user_id, error=str(e))
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Failed to retrieve storage information"
        )

@app.get("/api/v1/storage/usage", response_model=StorageUsageResponse)
async def get_storage_usage(user_info = Depends(get_current_user)):
    """Get storage usage for the current user"""
    user_id = user_info.uid
    
    try:
        usage_result = await storage_service.get_storage_usage(user_id)
        return StorageUsageResponse(
            used_bytes=usage_result.used_bytes,
            quota_bytes=usage_result.quota_bytes,
            usage_percent=usage_result.usage_percent,
            last_updated=usage_result.last_updated
        )
        
    except Exception as e:
        logger.error("Failed to get storage usage", user_id=user_id, error=str(e))
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Failed to retrieve storage usage"
        )

@app.delete("/api/v1/storage")
async def cleanup_storage(user_info = Depends(get_current_user)):
    """Clean up storage for the current user"""
    user_id = user_info.uid
    
    try:
        cleanup_result = await storage_service.cleanup_storage(user_id)
        return {
            "message": "Storage cleanup completed", 
            "success": cleanup_result.success,
            "user_id": cleanup_result.user_id,
            "cleanup_timestamp": cleanup_result.cleanup_timestamp
        }
        
    except Exception as e:
        logger.error("Storage cleanup failed", user_id=user_id, error=str(e))
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Failed to cleanup storage"
        )

if __name__ == "__main__":
    # Configure structured logging
    structlog.configure(
        processors=[
            structlog.stdlib.filter_by_level,
            structlog.stdlib.add_logger_name,
            structlog.stdlib.add_log_level,
            structlog.stdlib.PositionalArgumentsFormatter(),
            structlog.processors.TimeStamper(fmt="iso"),
            structlog.processors.StackInfoRenderer(),
            structlog.processors.format_exc_info,
            structlog.dev.ConsoleRenderer()
        ],
        context_class=dict,
        logger_factory=structlog.stdlib.LoggerFactory(),
        wrapper_class=structlog.stdlib.BoundLogger,
        cache_logger_on_first_use=True,
    )
    
    import uvicorn
    port = int(os.getenv("PORT", 8000))
    
    logger.info("Starting API server", port=port)
    uvicorn.run(
        "main:app",
        host="0.0.0.0",
        port=port,
        reload=False,
        log_config=None  # Use structlog instead
    )