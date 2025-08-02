"""Logging configuration for the CLI Executor."""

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
    logger = structlog.get_logger("timemachine.cli-executor")
    
    # Log configuration on startup
    logger.info(
        "Logging configured",
        level=settings.log_level,
        format=settings.log_format,
        environment=settings.environment,
        node_id=settings.node_id
    )
    
    return logger


def log_operation_context(operation: str, user_id: str = None, **kwargs) -> Dict[str, Any]:
    """Create operation context for logging."""
    settings = get_settings()
    
    context = {
        "operation": operation,
        "service": "cli-executor",
        "node_id": settings.node_id
    }
    
    if user_id:
        context["user_id"] = user_id
    
    context.update(kwargs)
    return context