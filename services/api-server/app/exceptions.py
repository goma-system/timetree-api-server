"""Custom exceptions for the Time Machine Storage API."""

from typing import Optional
from fastapi import HTTPException


class StorageAPIException(Exception):
    """Base exception for all storage API related errors."""
    
    def __init__(self, message: str) -> None:
        self.message = message
        super().__init__(self.message)


class StorageCapacityException(StorageAPIException):
    """Raised when all storage nodes are at maximum capacity."""
    
    def __init__(self, message: str = "All storage nodes at maximum capacity") -> None:
        super().__init__(message)


class NodeUnavailableException(StorageAPIException):
    """Raised when assigned node is unavailable."""
    
    def __init__(self, node_id: str, message: Optional[str] = None) -> None:
        self.node_id = node_id
        message = message or f"Node {node_id} is unavailable"
        super().__init__(message)


class UserAlreadyExistsException(StorageAPIException):
    """Raised when user already has storage allocated."""
    
    def __init__(self, user_id: str) -> None:
        self.user_id = user_id
        super().__init__(f"Storage already allocated for user {user_id}")


class AuthenticationException(StorageAPIException):
    """Raised when authentication fails."""
    
    def __init__(self, message: str = "Authentication failed") -> None:
        super().__init__(message)


class ValidationException(StorageAPIException):
    """Raised when input validation fails."""
    
    def __init__(self, field: str, message: str) -> None:
        self.field = field
        super().__init__(f"Validation error for {field}: {message}")


def storage_exception_handler(exc: StorageAPIException) -> HTTPException:
    """Convert storage exceptions to HTTP exceptions."""
    
    if isinstance(exc, StorageCapacityException):
        return HTTPException(status_code=503, detail=exc.message)
    elif isinstance(exc, NodeUnavailableException):
        return HTTPException(status_code=503, detail=exc.message)
    elif isinstance(exc, UserAlreadyExistsException):
        return HTTPException(status_code=409, detail=exc.message)
    elif isinstance(exc, AuthenticationException):
        return HTTPException(status_code=401, detail=exc.message)
    elif isinstance(exc, ValidationException):
        return HTTPException(status_code=400, detail=exc.message)
    else:
        return HTTPException(status_code=500, detail=exc.message)