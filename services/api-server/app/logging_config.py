"""Logging configuration for the Time Machine Storage API."""

import logging
import sys
from typing import Dict, Any

import structlog
from structlog.typing import FilteringBoundLogger

from .config import get_settings


def configure_logging() -> FilteringBoundLogger:
    """Configure structured logging with proper formatting and levels."""
    
    settings = get_settings()
    
    # Configure standard library logging
    logging.basicConfig(
        format="%(message)s",
        stream=sys.stdout,
        level=getattr(logging, settings.log_level.upper())
    )
    
    # Configure structlog
    processors = [
        structlog.contextvars.merge_contextvars,
        structlog.processors.add_log_level,
        structlog.processors.TimeStamper(fmt="iso"),
        structlog.processors.StackInfoRenderer(),
        structlog.processors.CallsiteParameterAdder(
            parameters={
                structlog.processors.CallsiteParameter.FILENAME,
                structlog.processors.CallsiteParameter.FUNC_NAME,
                structlog.processors.CallsiteParameter.LINENO,
            }
        ),
    ]
    
    # Add environment-specific processors
    if settings.is_development:
        processors.extend([
            structlog.dev.set_exc_info,
            structlog.dev.ConsoleRenderer(colors=True)
        ])
    else:
        processors.extend([
            structlog.processors.dict_tracebacks,
            structlog.processors.JSONRenderer()
        ])
    
    structlog.configure(
        processors=processors,
        wrapper_class=structlog.make_filtering_bound_logger(
            getattr(logging, settings.log_level.upper())
        ),
        logger_factory=structlog.stdlib.LoggerFactory(),
        cache_logger_on_first_use=True,
    )
    
    # Create and return the main logger
    logger = structlog.get_logger("timemachine.api")
    
    # Log configuration on startup
    logger.info(
        "Logging configured",
        level=settings.log_level,
        format=settings.log_format,
        environment=settings.environment
    )
    
    return logger


def log_request_middleware(request_id: str) -> Dict[str, Any]:
    """Create request context for logging."""
    return {
        "request_id": request_id,
        "service": "api-server"
    }


def log_operation_context(operation: str, user_id: str = None, **kwargs) -> Dict[str, Any]:
    """Create operation context for logging."""
    context = {
        "operation": operation,
        "service": "api-server"
    }
    
    if user_id:
        context["user_id"] = user_id
    
    context.update(kwargs)
    return context