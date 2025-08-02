#!/usr/bin/env python3
"""
CLI Executor HTTP Server

Privileged service that exposes CLI operations via HTTP API.
This is the ONLY service that should have privileged access.

Security Note:
- This service requires root/sudo privileges
- Should only be accessible from API server
- All operations are logged for audit trail
"""

import os
import asyncio
from contextlib import asynccontextmanager
from typing import Optional, AsyncGenerator
from fastapi import FastAPI, HTTPException, status, Request

# Configuration and logging
from app.config import get_settings
from app.logging_config import configure_logging, log_operation_context

# Routers
from app.routers import health, storage

# Exception handling
from app.exceptions import CLIExecutorException, cli_exception_handler

# Initialize configuration and logging
settings = get_settings()
logger = configure_logging()


@asynccontextmanager
async def lifespan(app: FastAPI) -> AsyncGenerator[None, None]:
    """FastAPI lifespan manager for startup/shutdown with error handling."""
    
    # Startup
    logger.info(
        "Starting CLI Executor HTTP Server",
        **log_operation_context("startup", node_id=settings.node_id)
    )
    
    try:
        # Pre-warm storage operations (validation will happen on first use)
        logger.info("CLI Executor initialized successfully")
        yield
    except Exception as e:
        logger.error("Failed to initialize CLI Executor", error=str(e), exc_info=True)
        raise
    finally:
        # Shutdown
        logger.info("Shutting down CLI Executor")


# Create FastAPI app with security considerations
app = FastAPI(
    title="CLI Executor API",
    description="Privileged storage operations service",
    version="1.0.0",
    lifespan=lifespan,
    docs_url="/docs" if settings.is_development else None,  # Disable docs in production
    redoc_url="/redoc" if settings.is_development else None,  # Disable redoc in production
    debug=settings.debug
)


# Add exception handlers
@app.exception_handler(CLIExecutorException)
async def cli_executor_exception_handler(request: Request, exc: CLIExecutorException):
    """Handle custom CLI executor exceptions."""
    logger.error(
        "CLI executor exception",
        **log_operation_context(
            "exception_handler",
            exception_type=type(exc).__name__,
            message=exc.message,
            path=request.url.path
        )
    )
    return cli_exception_handler(exc)


@app.exception_handler(Exception)
async def general_exception_handler(request: Request, exc: Exception):
    """Handle unexpected exceptions with proper logging."""
    logger.error(
        "Unexpected exception",
        **log_operation_context(
            "exception_handler",
            exception_type=type(exc).__name__,
            message=str(exc),
            path=request.url.path
        ),
        exc_info=True
    )
    return HTTPException(status_code=500, detail="Internal server error")


# Include routers
app.include_router(health.router, tags=["health"])
app.include_router(storage.router, tags=["storage"])


# Root endpoint
@app.get("/")
async def root():
    """Root endpoint with service information."""
    return {
        "service": "cli-executor",
        "version": "1.0.0",
        "node_id": settings.node_id,
        "environment": settings.environment,
        "status": "running"
    }


if __name__ == "__main__":
    import uvicorn
    
    uvicorn.run(
        "main:app",
        host=settings.host,
        port=settings.port,
        reload=settings.is_development,
        log_level=settings.log_level.lower()
    )