"""Configuration management for the CLI Executor."""

import os
from typing import Optional
from pydantic import field_validator
from pydantic_settings import BaseSettings


class CLIExecutorSettings(BaseSettings):
    """CLI Executor configuration with validation and type safety."""
    
    # Environment
    environment: str = "development"
    debug: bool = False
    
    # Node identification
    node_id: str = "node-001"
    
    # Server settings
    host: str = "0.0.0.0"
    port: int = 8001
    
    # Storage settings
    cephfs_path: str = "/mnt/cephfs"
    
    # Operation timeouts (in seconds)
    allocation_timeout: int = 600  # 10 minutes
    cleanup_timeout: int = 300     # 5 minutes
    usage_timeout: int = 60        # 1 minute
    
    # System command settings
    use_sudo: bool = True
    max_retries: int = 3
    retry_delay: int = 5  # seconds
    
    # Logging
    log_level: str = "INFO"
    log_format: str = "json"
    
    # Security settings
    allowed_user_pattern: str = r"^[a-zA-Z0-9_-]{1,32}$"
    min_quota_bytes: int = 1024 * 1024  # 1MB minimum
    max_quota_bytes: int = 1024 * 1024 * 1024 * 1024  # 1TB maximum
    
    @field_validator('environment')
    def validate_environment(cls, v: str) -> str:
        if v not in ['development', 'staging', 'production']:
            raise ValueError('Environment must be one of: development, staging, production')
        return v
    
    @field_validator('node_id')
    def validate_node_id(cls, v: str) -> str:
        if not v or len(v) > 64:
            raise ValueError('Node ID must be 1-64 characters')
        return v
    
    @field_validator('cephfs_path')
    def validate_cephfs_path(cls, v: str) -> str:
        if not v or not v.startswith('/'):
            raise ValueError('CephFS path must be an absolute path')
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
    def sudo_prefix(self) -> str:
        """Get sudo prefix for system commands."""
        return "sudo " if self.use_sudo else ""
    
    model_config = {
        "env_file": ".env",
        "env_prefix": "CE_"  # Environment variables prefixed with CE_ (CLI Executor)
    }


# Global settings instance
settings = CLIExecutorSettings()


def get_settings() -> CLIExecutorSettings:
    """Get the current settings instance."""
    return settings