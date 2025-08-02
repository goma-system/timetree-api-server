from pydantic import BaseModel, Field
from typing import Optional
from datetime import datetime

class StorageAllocationRequest(BaseModel):
    quota_bytes: int = Field(
        default=268435456000,  # 250 GiB in bytes  
        ge=53687091200,        # 50 GiB minimum
        le=1073741824000,      # 1 TiB maximum
        description="Storage quota in bytes"
    )
    password: str = Field(..., min_length=8, max_length=128, description="SMB password")

class StorageAllocationResponse(BaseModel):
    smb_endpoint: str
    username: str
    quota_bytes: int
    created_at: str
    task_id: str
    # Additional info from new schema
    node_id: str
    subscription_id: Optional[str] = None

class StorageUsageResponse(BaseModel):
    used_bytes: int
    quota_bytes: int
    usage_percent: float
    last_updated: str
    # Additional capacity info
    max_capacity_bytes: Optional[int] = None
    available_slots_on_node: Optional[int] = None

class StorageInfoResponse(BaseModel):
    smb_endpoint: str
    username: str
    node_id: str
    status: str
    allocated_at: Optional[str] = None
    # Enhanced user information
    display_name: Optional[str] = None
    subscription_id: Optional[str] = None
    data_retention_end_date: Optional[str] = None

class TaskStatusResponse(BaseModel):
    task_id: str
    status: str  # pending, running, completed, failed
    created_at: str
    completed_at: Optional[str] = None
    error: Optional[str] = None

class NodeStatusResponse(BaseModel):
    """Response model for node status information"""
    node_id: str
    hostname: str
    max_users: int
    current_users: int
    usage_percent: float
    healthy: bool
    max_capacity_bytes: int
    available_slots: int
    last_updated: str

class UserProfileResponse(BaseModel):
    """Response model for user profile information"""
    uid: str
    email: str
    display_name: Optional[str] = None
    photo_url: Optional[str] = None
    created_at: str
    last_login_at: Optional[str] = None
    current_subscription_id: Optional[str] = None
    assigned_node: Optional[str] = None
    data_retention_policy: Optional[dict] = None

