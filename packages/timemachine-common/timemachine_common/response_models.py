"""
Response models for internal service communication

Defines typed models for JSON responses and data structures
to replace raw Dict usage throughout the application.
"""

from pydantic import BaseModel, Field
from typing import List, Optional, Dict, Any
from datetime import datetime


class AuthTokenResponse(BaseModel):
    """Response model for Firebase token verification"""
    uid: str = Field(..., description="User ID from Firebase")
    email: str = Field(..., description="User email")
    email_verified: bool = Field(default=False, description="Email verification status")
    name: Optional[str] = Field(None, description="User display name")
    picture: Optional[str] = Field(None, description="User profile picture URL")
    

class AllocationResult(BaseModel):
    """Result model for storage allocation operations"""
    success: bool = Field(..., description="Operation success status")
    user_id: str = Field(..., description="User identifier")
    quota_bytes: int = Field(..., description="Allocated quota in bytes")
    directory: str = Field(..., description="Storage directory path")
    node_id: Optional[str] = Field(None, description="Assigned node ID")
    created_at: Optional[str] = Field(None, description="Creation timestamp")


class CleanupResult(BaseModel):
    """Result model for storage cleanup operations"""
    success: bool = Field(..., description="Operation success status")
    user_id: str = Field(..., description="User identifier")
    removed_items: List[str] = Field(default_factory=list, description="List of removed items")
    cleanup_timestamp: str = Field(..., description="Cleanup completion timestamp")


class UsageResult(BaseModel):
    """Result model for storage usage queries"""
    used_bytes: int = Field(..., description="Currently used bytes")
    quota_bytes: int = Field(..., description="Total quota in bytes")
    usage_percent: float = Field(..., description="Usage percentage")
    last_updated: Optional[str] = Field(None, description="Last update timestamp")


class NodeConfiguration(BaseModel):
    """Model for static node configuration"""
    hostname: str = Field(..., description="Node hostname")
    max_users: int = Field(..., description="Maximum users for this node")
    static_id: Optional[str] = Field(None, description="Static node identifier")
    
    class Config:
        extra = "forbid"  # Prevent additional fields
    

class NodeConfigurations(BaseModel):
    """Model for complete node configuration mapping"""
    nodes: Dict[str, NodeConfiguration] = Field(..., description="Node ID to configuration mapping")
    
    @classmethod
    def from_dict(cls, config_dict: Dict[str, Any]) -> 'NodeConfigurations':
        """Create from raw dictionary (for environment variable parsing)"""
        nodes = {}
        for node_id, node_data in config_dict.items():
            nodes[node_id] = NodeConfiguration(**node_data)
        return cls(nodes=nodes)
    
    def get_node_config(self, node_id: str) -> Optional[NodeConfiguration]:
        """Get configuration for a specific node"""
        return self.nodes.get(node_id)
    
    def get_all_node_ids(self) -> List[str]:
        """Get list of all configured node IDs"""
        return list(self.nodes.keys())


class NodeStatus(BaseModel):
    """Model for node health and status information"""
    node_id: str = Field(..., description="Node identifier")
    hostname: str = Field(..., description="Node hostname")
    max_users: int = Field(..., description="Maximum user capacity")
    current_users: int = Field(..., description="Current user count")
    usage_percent: float = Field(..., description="Capacity usage percentage")
    healthy: bool = Field(..., description="Node health status")
    max_capacity_bytes: int = Field(..., description="Maximum storage capacity in bytes")
    available_slots: int = Field(..., description="Available user slots")
    last_updated: Optional[str] = Field(None, description="Last status update")


class NodeStatusCollection(BaseModel):
    """Collection of node status information"""
    nodes: Dict[str, NodeStatus] = Field(..., description="Node ID to status mapping")
    
    def get_healthy_nodes(self) -> List[NodeStatus]:
        """Get list of healthy nodes"""
        return [status for status in self.nodes.values() if status.healthy]
    
    def get_available_nodes(self) -> List[NodeStatus]:
        """Get list of nodes with available capacity"""
        return [status for status in self.nodes.values() if status.available_slots > 0]


class ConsistencyIssues(BaseModel):
    """Model for data consistency verification results"""
    orphaned_users: List[str] = Field(default_factory=list, description="Users with invalid node assignments")
    inconsistent_mappings: List[str] = Field(default_factory=list, description="Users with mapping inconsistencies")
    
    @property
    def has_issues(self) -> bool:
        """Check if any consistency issues exist"""
        return len(self.orphaned_users) > 0 or len(self.inconsistent_mappings) > 0
    
    @property
    def total_issues(self) -> int:
        """Total number of consistency issues"""
        return len(self.orphaned_users) + len(self.inconsistent_mappings)


class StorageInfoResult(BaseModel):
    """Model for detailed storage information"""
    smb_endpoint: str = Field(..., description="SMB connection endpoint")
    username: str = Field(..., description="Username for SMB connection")
    node_id: str = Field(..., description="Assigned storage node ID")
    status: str = Field(..., description="Storage allocation status")
    allocated_at: Optional[str] = Field(None, description="Allocation timestamp")
    display_name: Optional[str] = Field(None, description="User display name")
    subscription_id: Optional[str] = Field(None, description="Current subscription ID")
    data_retention_end_date: Optional[str] = Field(None, description="Data retention end date")


class HttpResponseResult(BaseModel):
    """Model for HTTP API response results"""
    status_code: int = Field(..., description="HTTP status code")
    success: bool = Field(..., description="Request success status")
    data: Optional[Dict[str, Any]] = Field(None, description="Response data")
    error: Optional[str] = Field(None, description="Error message if failed")
    
    @classmethod
    def success_response(cls, data: Dict[str, Any], status_code: int = 200) -> 'HttpResponseResult':
        """Create a successful response"""
        return cls(status_code=status_code, success=True, data=data)
    
    @classmethod
    def error_response(cls, error: str, status_code: int = 500) -> 'HttpResponseResult':
        """Create an error response"""
        return cls(status_code=status_code, success=False, error=error)