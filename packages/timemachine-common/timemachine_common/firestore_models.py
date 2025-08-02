"""
Firestore data models using Pydantic

Defines the schema for Users and Nodes collections in Firestore
with proper typing and validation.
"""

from pydantic import BaseModel, Field, validator
from typing import Optional
from datetime import datetime
from google.cloud.firestore import DocumentReference


class DataRetention(BaseModel):
    """Data retention policy for user subscriptions"""
    subscription_end_date: Optional[datetime] = Field(None, description="구독 종료일")
    data_destruction_date: Optional[datetime] = Field(None, description="데이터 소멸 예정일")
    grace_period_days: int = Field(default=30, description="유예 기간 (일)")
    
    @validator('grace_period_days')
    def validate_grace_period(cls, v):
        if v < 0:
            raise ValueError('Grace period must be non-negative')
        return v


class UserDocument(BaseModel):
    """
    User document model for Firestore Users collection.
    
    Collections: users/{uid}
    """
    
    # Basic user information
    email: str = Field(..., description="사용자 이메일")
    display_name: Optional[str] = Field(None, description="사용자 표시명")
    photo_url: Optional[str] = Field(None, description="프로필 사진 URL")
    created_at: datetime = Field(..., description="계정 생성일")
    updated_at: datetime = Field(..., description="마지막 업데이트")
    last_login_at: Optional[datetime] = Field(None, description="마지막 로그인")
    
    # Subscription connection information
    current_subscription_id: Optional[str] = Field(None, description="현재 활성 구독 ID")
    node: Optional[str] = Field(None, description="배정된 노드 reference (node ID)")
    quota_bytes: Optional[int] = Field(None, description="할당된 저장소 할당량 (bytes)")
    
    # Data management policy
    data_retention: DataRetention = Field(default_factory=DataRetention, description="데이터 관리 정책")
    
    class Config:
        json_encoders = {
            datetime: lambda v: v.isoformat() + 'Z'
        }
    
    @validator('email')
    def validate_email(cls, v):
        if '@' not in v:
            raise ValueError('Invalid email format')
        return v.lower()
    
    def to_firestore_dict(self) -> dict:
        """Convert to Firestore-compatible dictionary"""
        data = self.dict()
        
        # Handle nested data_retention object
        if 'data_retention' in data:
            retention = data.pop('data_retention')
            for key, value in retention.items():
                data[f'dataRetention.{key.replace("_", "")}'] = value
        
        return data
    
    @classmethod
    def from_firestore_dict(cls, data: dict, uid: str = None) -> 'UserDocument':
        """Create from Firestore document data"""
        # Handle nested dataRetention fields
        data_retention = {}
        keys_to_remove = []
        
        for key, value in data.items():
            if key.startswith('dataRetention.'):
                field_name = key[13:]  # Remove 'dataRetention.' prefix
                # Convert camelCase to snake_case
                if field_name == 'subscriptionEndDate':
                    data_retention['subscription_end_date'] = value
                elif field_name == 'dataDestructionDate':
                    data_retention['data_destruction_date'] = value
                elif field_name == 'gracePeriodDays':
                    data_retention['grace_period_days'] = value
                keys_to_remove.append(key)
        
        # Remove processed keys
        for key in keys_to_remove:
            data.pop(key)
        
        # Add data_retention if we have any retention data
        if data_retention:
            data['data_retention'] = data_retention
        
        return cls(**data)


class NodeDocument(BaseModel):
    """
    Node document model for Firestore Nodes collection.
    
    Collections: nodes/{nodeId}
    """
    
    host_name: str = Field(..., description="노드 접근 포인트")
    max_users: int = Field(..., description="수용가능한 최대 유저")
    current_users_by_node: int = Field(default=0, description="노드에 쿼리 해서 얻은 값")
    max_capacity_bytes: int = Field(..., description="최대 용량 (bytes)")
    updated_at: datetime = Field(..., description="마지막 업데이트")
    
    class Config:
        json_encoders = {
            datetime: lambda v: v.isoformat() + 'Z'
        }
    
    @validator('max_users')
    def validate_max_users(cls, v):
        if v <= 0:
            raise ValueError('Max users must be positive')
        return v
    
    @validator('current_users_by_node')
    def validate_current_users(cls, v):
        if v < 0:
            raise ValueError('Current users count cannot be negative')
        return v
    
    @validator('max_capacity_bytes')
    def validate_max_capacity(cls, v):
        if v <= 0:
            raise ValueError('Max capacity must be positive')
        return v
    
    def to_firestore_dict(self) -> dict:
        """Convert to Firestore-compatible dictionary"""
        data = self.dict()
        
        # Convert snake_case to camelCase for Firestore
        firestore_data = {}
        for key, value in data.items():
            if key == 'host_name':
                firestore_data['hostName'] = value
            elif key == 'max_users':
                firestore_data['maxUsers'] = value
            elif key == 'current_users_by_node':
                firestore_data['currentUsersByNode'] = value
            elif key == 'max_capacity_bytes':
                firestore_data['maxCapacityBytes'] = value
            elif key == 'updated_at':
                firestore_data['updatedAt'] = value
            else:
                firestore_data[key] = value
        
        return firestore_data
    
    @classmethod
    def from_firestore_dict(cls, data: dict) -> 'NodeDocument':
        """Create from Firestore document data"""
        # Convert camelCase to snake_case
        converted_data = {}
        for key, value in data.items():
            if key == 'hostName':
                converted_data['host_name'] = value
            elif key == 'maxUsers':
                converted_data['max_users'] = value
            elif key == 'currentUsersByNode':
                converted_data['current_users_by_node'] = value
            elif key == 'maxCapacityBytes':
                converted_data['max_capacity_bytes'] = value
            elif key == 'updatedAt':
                converted_data['updated_at'] = value
            else:
                converted_data[key] = value
        
        return cls(**converted_data)
    
    @property
    def usage_percentage(self) -> float:
        """Calculate current usage percentage"""
        if self.max_users == 0:
            return 0.0
        return (self.current_users_by_node / self.max_users) * 100
    
    @property
    def is_at_capacity(self) -> bool:
        """Check if node is at maximum capacity"""
        return self.current_users_by_node >= self.max_users
    
    @property
    def available_slots(self) -> int:
        """Get number of available user slots"""
        return max(0, self.max_users - self.current_users_by_node)


class UserNodeMapping(BaseModel):
    """
    Deprecated: User-node mapping model.
    
    This is now handled by the 'node' field in UserDocument.
    Kept for migration purposes.
    """
    user_id: str = Field(..., description="사용자 ID")
    node_id: str = Field(..., description="배정된 노드 ID")
    created_at: datetime = Field(..., description="배정 생성일")
    updated_at: datetime = Field(..., description="마지막 업데이트")
    
    class Config:
        json_encoders = {
            datetime: lambda v: v.isoformat() + 'Z'
        }


class NodeHeartbeat(BaseModel):
    """
    Node heartbeat model for monitoring node health.
    
    Collections: node_heartbeats/{nodeId}
    """
    node_id: str = Field(..., description="노드 ID")
    timestamp: datetime = Field(..., description="하트비트 타임스탬프")
    unix_timestamp: int = Field(..., description="Unix 타임스탬프 (빠른 비교용)")
    
    class Config:
        json_encoders = {
            datetime: lambda v: v.isoformat() + 'Z'
        }
    
    def is_healthy(self, timeout_seconds: int = 300) -> bool:
        """Check if node is healthy based on heartbeat age"""
        from datetime import datetime, timezone
        import time
        
        current_time = int(time.time())
        return (current_time - self.unix_timestamp) < timeout_seconds