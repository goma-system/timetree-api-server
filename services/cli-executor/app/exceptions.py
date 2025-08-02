"""Custom exceptions for the CLI Executor."""

from typing import Optional
from fastapi import HTTPException


class CLIExecutorException(Exception):
    """Base exception for all CLI executor related errors."""
    
    def __init__(self, message: str) -> None:
        self.message = message
        super().__init__(self.message)


class StorageOperationException(CLIExecutorException):
    """Raised when storage operations fail."""
    
    def __init__(self, operation: str, user_id: str, message: str) -> None:
        self.operation = operation
        self.user_id = user_id
        super().__init__(f"Storage operation '{operation}' failed for user {user_id}: {message}")


class SystemCommandException(CLIExecutorException):
    """Raised when system commands fail."""
    
    def __init__(self, command: str, return_code: int, stderr: str = "") -> None:
        self.command = command
        self.return_code = return_code
        self.stderr = stderr
        message = f"Command '{command}' failed with return code {return_code}"
        if stderr:
            message += f": {stderr}"
        super().__init__(message)


class ValidationException(CLIExecutorException):
    """Raised when input validation fails."""
    
    def __init__(self, field: str, value: str, reason: str) -> None:
        self.field = field
        self.value = value
        self.reason = reason
        super().__init__(f"Validation failed for {field}='{value}': {reason}")


class InsufficientPermissionsException(CLIExecutorException):
    """Raised when operation requires elevated permissions."""
    
    def __init__(self, operation: str) -> None:
        self.operation = operation
        super().__init__(f"Insufficient permissions for operation: {operation}")


class CephFSException(CLIExecutorException):
    """Raised when CephFS operations fail."""
    
    def __init__(self, operation: str, path: str, message: str) -> None:
        self.operation = operation
        self.path = path
        super().__init__(f"CephFS {operation} failed for path '{path}': {message}")


class UserManagementException(CLIExecutorException):
    """Raised when Linux user management operations fail."""
    
    def __init__(self, operation: str, user_id: str, message: str) -> None:
        self.operation = operation
        self.user_id = user_id
        super().__init__(f"User {operation} failed for '{user_id}': {message}")


class SambaException(CLIExecutorException):
    """Raised when Samba operations fail."""
    
    def __init__(self, operation: str, user_id: str, message: str) -> None:
        self.operation = operation
        self.user_id = user_id
        super().__init__(f"Samba {operation} failed for user '{user_id}': {message}")


def cli_exception_handler(exc: CLIExecutorException) -> HTTPException:
    """Convert CLI executor exceptions to HTTP exceptions."""
    
    if isinstance(exc, ValidationException):
        return HTTPException(status_code=400, detail=exc.message)
    elif isinstance(exc, InsufficientPermissionsException):
        return HTTPException(status_code=403, detail=exc.message)
    elif isinstance(exc, (StorageOperationException, SystemCommandException, 
                         CephFSException, UserManagementException, SambaException)):
        return HTTPException(status_code=500, detail=exc.message)
    else:
        return HTTPException(status_code=500, detail=exc.message)