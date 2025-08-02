"""Storage operations router for CLI Executor."""

from fastapi import APIRouter, HTTPException, Depends
from pydantic import BaseModel, validator

from ..lib.storage_operations import StorageOperations
from ..logging_config import log_operation_context
from timemachine_common import AllocationResult, CleanupResult, UsageResult
import structlog

logger = structlog.get_logger()
router = APIRouter()

# Global storage operations instance
_storage_operations: StorageOperations = None


def get_storage_operations() -> StorageOperations:
    """Get storage operations instance."""
    global _storage_operations
    if _storage_operations is None:
        _storage_operations = StorageOperations()
    return _storage_operations


class AllocationRequest(BaseModel):
    """Request model for storage allocation."""
    
    user_id: str
    quota_bytes: int
    password: str
    
    @validator('user_id')
    def validate_user_id(cls, v: str) -> str:
        """Validate user_id format."""
        if not v or not v.strip():
            raise ValueError('user_id cannot be empty')
        if len(v) > 32:
            raise ValueError('user_id too long (max 32 characters)')
        if not v.replace('_', '').replace('-', '').isalnum():
            raise ValueError('user_id contains invalid characters')
        return v.strip()
    
    @validator('quota_bytes')
    def validate_quota_bytes(cls, v: int) -> int:
        """Validate quota_bytes is positive."""
        if v <= 0:
            raise ValueError('quota_bytes must be positive')
        return v
    
    @validator('password')
    def validate_password(cls, v: str) -> str:
        """Validate password is not empty."""
        if not v:
            raise ValueError('password cannot be empty')
        return v


@router.post("/allocate", response_model=AllocationResult)
async def allocate_storage(
    request: AllocationRequest,
    storage_ops: StorageOperations = Depends(get_storage_operations)
):
    """
    Allocate storage for a user.
    
    This endpoint performs a complete storage allocation:
    1. Creates a Linux user account
    2. Creates user directory in CephFS
    3. Sets CephFS quota
    4. Creates Samba user for SMB access
    
    Args:
        request: Storage allocation request with user_id, quota_bytes, and password
        
    Returns:
        AllocationResult: Result of the allocation operation
        
    Raises:
        HTTPException: If allocation fails or validation error occurs
    """
    logger.info(
        "Received storage allocation request",
        **log_operation_context("allocate_request", request.user_id, quota_bytes=request.quota_bytes)
    )
    
    try:
        result = await storage_ops.allocate_user_storage(
            request.user_id,
            request.quota_bytes,
            request.password
        )
        
        logger.info(
            "Storage allocation completed successfully",
            **log_operation_context("allocate_complete", request.user_id)
        )
        
        return result
        
    except Exception as e:
        logger.error(
            "Storage allocation failed",
            **log_operation_context("allocate_error", request.user_id, error=str(e))
        )
        # Exception will be handled by global exception handler
        raise


@router.delete("/cleanup/{user_id}", response_model=CleanupResult)
async def cleanup_storage(
    user_id: str,
    storage_ops: StorageOperations = Depends(get_storage_operations)
):
    """
    Clean up all storage for a user.
    
    This endpoint performs complete storage cleanup:
    1. Removes Samba user
    2. Removes user directory and all data
    3. Removes Linux user account
    
    Args:
        user_id: User identifier to clean up
        
    Returns:
        CleanupResult: Result of the cleanup operation
        
    Raises:
        HTTPException: If cleanup fails or validation error occurs
    """
    logger.info(
        "Received storage cleanup request",
        **log_operation_context("cleanup_request", user_id)
    )
    
    try:
        result = await storage_ops.cleanup_user_storage(user_id)
        
        logger.info(
            "Storage cleanup completed",
            **log_operation_context("cleanup_complete", user_id, success=result.success)
        )
        
        return result
        
    except Exception as e:
        logger.error(
            "Storage cleanup failed",
            **log_operation_context("cleanup_error", user_id, error=str(e))
        )
        # Exception will be handled by global exception handler
        raise


@router.get("/usage/{user_id}", response_model=UsageResult)
async def get_storage_usage(
    user_id: str,
    storage_ops: StorageOperations = Depends(get_storage_operations)
):
    """
    Get storage usage information for a user.
    
    Returns current disk usage and quota information for the specified user.
    
    Args:
        user_id: User identifier to get usage for
        
    Returns:
        UsageResult: Current usage statistics
        
    Raises:
        HTTPException: If usage retrieval fails or user not found
    """
    logger.debug(
        "Received storage usage request",
        **log_operation_context("usage_request", user_id)
    )
    
    try:
        result = await storage_ops.get_user_usage(user_id)
        
        logger.debug(
            "Storage usage retrieved successfully",
            **log_operation_context("usage_complete", user_id, used_bytes=result.used_bytes)
        )
        
        return result
        
    except Exception as e:
        logger.error(
            "Storage usage retrieval failed",
            **log_operation_context("usage_error", user_id, error=str(e))
        )
        # Exception will be handled by global exception handler
        raise