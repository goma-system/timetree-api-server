"""Configuration management for the Time Machine Storage API."""

import os
from typing import Optional, List
from pydantic import field_validator
from pydantic_settings import BaseSettings


class APISettings(BaseSettings):
    """API Server configuration with validation and type safety."""
    
    # Environment
    environment: str = "development"
    debug: bool = False
    
    # Server settings
    host: str = "0.0.0.0"
    port: int = 8000
    workers: int = 1
    
    # Firebase configuration
    firebase_credentials_path: str = "/app/secrets/firebase-key.json"
    
    # CLI Executor settings
    cli_executor_port: int = 8001
    cli_executor_timeout: int = 300  # 5 minutes
    cli_executor_usage_timeout: int = 30  # 30 seconds
    
    # HTTP client settings
    http_connection_pool_size: int = 100
    http_connection_per_host: int = 10
    http_dns_cache_ttl: int = 300
    http_keepalive_timeout: int = 30
    
    # CORS settings
    cors_origins: List[str] = ["*"]  # Configure for production
    cors_allow_credentials: bool = True
    cors_allow_methods: List[str] = ["GET", "POST", "PUT", "DELETE"]
    cors_allow_headers: List[str] = ["*"]
    
    # Logging
    log_level: str = "INFO"
    log_format: str = "json"
    
    # Static node configuration
    static_node_config: Optional[str] = None
    
    # Redis configuration (for caching and heartbeats)
    redis_url: str = "redis://localhost:6379"
    
    # CephFS configuration
    cephfs_path: str = "/mnt/cephfs"
    
    @field_validator('environment')
    def validate_environment(cls, v: str) -> str:
        if v not in ['development', 'staging', 'production']:
            raise ValueError('Environment must be one of: development, staging, production')
        return v
    
    @field_validator('log_level')
    def validate_log_level(cls, v: str) -> str:
        if v not in ['DEBUG', 'INFO', 'WARNING', 'ERROR', 'CRITICAL']:
            raise ValueError('Log level must be one of: DEBUG, INFO, WARNING, ERROR, CRITICAL')
        return v
    
    @field_validator('log_format')
    def validate_log_format(cls, v: str) -> str:
        if v not in ['json', 'text']:
            raise ValueError('Log format must be one of: json, text')
        return v
    
    @property
    def is_production(self) -> bool:
        """Check if running in production environment."""
        return self.environment == "production"
    
    @property
    def is_development(self) -> bool:
        """Check if running in development environment."""
        return self.environment == "development"
    
    @property
    def show_docs(self) -> bool:
        """Whether to show API documentation endpoints."""
        return not self.is_production
    
    model_config = {
        "env_file": ".env",
        "env_prefix": "TM_"  # Environment variables prefixed with TM_
    }


# Global settings instance
settings = APISettings()


def get_settings() -> APISettings:
    """Get the current settings instance."""
    return settings