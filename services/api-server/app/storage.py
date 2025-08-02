"""Storage service with connection pooling and performance optimizations."""

import aiohttp
import asyncio
import structlog
from typing import Optional, Dict, Any
from datetime import datetime
import os

# Common models from shared package
from timemachine_common import (
    AllocationResult, CleanupResult, UsageResult, StorageInfoResult
)

logger = structlog.get_logger()

class StorageService:
    """
    Storage service for the API server with connection pooling.
    
    This service handles storage operations by making HTTP requests
    to CLI executor services on the appropriate nodes with optimized
    connection management and proper error handling.
    """
    
    def __init__(self, node_selector, firestore_client) -> None:
        self.node_selector = node_selector
        self.firestore_client = firestore_client
        self.cli_executor_port = int(os.getenv("CLI_EXECUTOR_PORT", "8001"))
        
        # Connection pool configuration for better performance
        connector = aiohttp.TCPConnector(
            limit=100,  # Total connection pool size
            limit_per_host=10,  # Max connections per host
            ttl_dns_cache=300,  # DNS cache TTL in seconds
            use_dns_cache=True,
            keepalive_timeout=30,
            enable_cleanup_closed=True
        )
        
        # Default timeout configuration
        timeout = aiohttp.ClientTimeout(
            total=300,  # 5 minutes for long operations
            connect=10,  # 10 seconds to establish connection
            sock_read=60  # 1 minute for socket read
        )
        
        self._session = aiohttp.ClientSession(
            connector=connector,
            timeout=timeout,
            headers={"User-Agent": "TimeMachine-API/1.0"}
        )
    
    async def close(self) -> None:
        """Close the HTTP session and cleanup resources."""
        if self._session and not self._session.closed:
            await self._session.close()
        
    async def allocate_storage(self, user_id: str, quota_bytes: int, password: str) -> AllocationResult:
        """
        Allocate storage for a user by calling CLI executor HTTP API.
        
        Args:
            user_id: User identifier
            quota_bytes: Storage quota in bytes
            password: SMB password
            
        Returns:
            Dict with allocation result
        """
        logger.info("Starting storage allocation", user_id=user_id, quota_bytes=quota_bytes)
        
        # Assign node to user
        node_id = self.node_selector.assign_node_to_user(user_id)
        
        # Make HTTP request to CLI executor on the assigned node
        cli_executor_url = f"http://{node_id}:{self.cli_executor_port}"
        
        allocation_data = {
            "user_id": user_id,
            "quota_bytes": quota_bytes,
            "password": password
        }
        
        try:
            async with self._session.post(
                f"{cli_executor_url}/allocate",
                json=allocation_data
            ) as response:
                    if response.status != 200:
                        error_text = await response.text()
                        raise Exception(f"CLI executor returned {response.status}: {error_text}")
                    
                    result = await response.json()
                    
                    # Store allocation metadata in Firestore
                    await self._store_allocation_metadata(user_id, node_id, quota_bytes, result)
                    
                    # Return typed allocation result
                    return AllocationResult(
                        success=True,
                        user_id=user_id,
                        quota_bytes=quota_bytes,
                        directory=result.get("directory", f"/storage/{user_id}"),
                        node_id=node_id,
                        created_at=datetime.now().isoformat()
                    )
                    
        except aiohttp.ClientError as e:
            logger.error("HTTP request to CLI executor failed", 
                       user_id=user_id, node_id=node_id, error=str(e))
            raise Exception(f"Failed to communicate with storage node {node_id}") from e
        except Exception as e:
            logger.error("Storage allocation failed", user_id=user_id, error=str(e))
            raise
    
    async def cleanup_storage(self, user_id: str) -> CleanupResult:
        """
        Clean up storage for a user by calling CLI executor HTTP API.
        
        Args:
            user_id: User identifier
            
        Returns:
            Dict with cleanup result
        """
        logger.info("Starting storage cleanup", user_id=user_id)
        
        # Get assigned node for user
        node_id = self.node_selector.get_assigned_node_for_user(user_id)
        if not node_id:
            raise Exception(f"No storage allocation found for user {user_id}")
        
        # Make HTTP request to CLI executor
        cli_executor_url = f"http://{node_id}:{self.cli_executor_port}"
        
        try:
            async with self._session.delete(
                f"{cli_executor_url}/cleanup/{user_id}"
            ) as response:
                    if response.status != 200:
                        error_text = await response.text()
                        raise Exception(f"CLI executor returned {response.status}: {error_text}")
                    
                    result = await response.json()
                    
                    # Remove allocation metadata from Firestore
                    await self._remove_allocation_metadata(user_id)
                    
                    # Return typed cleanup result
                    return CleanupResult(
                        success=True,
                        user_id=user_id,
                        removed_items=result.get("removed_items", []),
                        cleanup_timestamp=datetime.now().isoformat()
                    )
                    
        except aiohttp.ClientError as e:
            logger.error("HTTP request to CLI executor failed", 
                       user_id=user_id, node_id=node_id, error=str(e))
            raise Exception(f"Failed to communicate with storage node {node_id}") from e
        except Exception as e:
            logger.error("Storage cleanup failed", user_id=user_id, error=str(e))
            raise
    
    async def get_storage_info(self, user_id: str) -> StorageInfoResult:
        """Get storage information for a user using new schema"""
        logger.info("Getting storage info", user_id=user_id)
        
        # Get user document from Firestore
        user_doc = self.firestore_client.get_user(user_id)
        
        if not user_doc:
            raise Exception(f"User {user_id} not found")
        
        if not user_doc.node:
            raise Exception(f"No storage allocation found for user {user_id}")
        
        node_id = user_doc.node
        hostname = self.node_selector.get_node_hostname(node_id)
        
        return StorageInfoResult(
            smb_endpoint=f"smb://{hostname}/{user_id}",
            username=user_id,
            node_id=node_id,
            status="active",
            allocated_at=user_doc.created_at.isoformat() if user_doc.created_at else None,
            display_name=user_doc.display_name,
            subscription_id=user_doc.current_subscription_id,
            data_retention_end_date=user_doc.data_retention.subscription_end_date.isoformat() 
                                   if user_doc.data_retention.subscription_end_date else None
        )
    
    async def get_storage_usage(self, user_id: str) -> UsageResult:
        """
        Get storage usage for a user by calling CLI executor HTTP API.
        
        Args:
            user_id: User identifier
            
        Returns:
            Dict with usage information
        """
        logger.info("Getting storage usage", user_id=user_id)
        
        # Get assigned node for user
        node_id = self.node_selector.get_assigned_node_for_user(user_id)
        if not node_id:
            raise Exception(f"No storage allocation found for user {user_id}")
        
        # Make HTTP request to CLI executor
        cli_executor_url = f"http://{node_id}:{self.cli_executor_port}"
        
        try:
            # Use shorter timeout for usage queries
            timeout = aiohttp.ClientTimeout(total=30)
            async with self._session.get(
                f"{cli_executor_url}/usage/{user_id}",
                timeout=timeout
            ) as response:
                    if response.status != 200:
                        error_text = await response.text()
                        raise Exception(f"CLI executor returned {response.status}: {error_text}")
                    
                    result = await response.json()
                    
                    # Return typed usage result
                    return UsageResult(
                        used_bytes=result.get("used_bytes", 0),
                        quota_bytes=result.get("quota_bytes", 0),
                        usage_percent=round(result.get("usage_percent", 0), 2),
                        last_updated=datetime.now().isoformat()
                    )
                    
        except aiohttp.ClientError as e:
            logger.error("HTTP request to CLI executor failed", 
                       user_id=user_id, node_id=node_id, error=str(e))
            raise Exception(f"Failed to communicate with storage node {node_id}") from e
        except Exception as e:
            logger.error("Get storage usage failed", user_id=user_id, error=str(e))
            raise
    
    async def _store_allocation_metadata(self, user_id: str, node_id: str, quota_bytes: int, cli_result: dict):
        """Store allocation metadata using new Firestore schema"""
        try:
            # Update user document with node assignment and quota
            success = self.firestore_client.assign_user_to_node(user_id, node_id, quota_bytes)
            
            if success:
                # Update user's last activity
                self.firestore_client.update_last_login(user_id)
                logger.info("Stored allocation metadata", user_id=user_id, node_id=node_id)
            else:
                logger.error("Failed to store allocation metadata", user_id=user_id, node_id=node_id)
                
        except Exception as e:
            logger.error("Error storing allocation metadata", 
                        user_id=user_id, node_id=node_id, error=str(e))
            raise
    
    async def _remove_allocation_metadata(self, user_id: str):
        """Remove allocation metadata using new Firestore schema"""
        try:
            # Remove user from their assigned node
            success = self.firestore_client.remove_user_from_node(user_id)
            
            if success:
                logger.info("Removed allocation metadata", user_id=user_id)
            else:
                logger.warning("No allocation found to remove", user_id=user_id)
                
        except Exception as e:
            logger.error("Error removing allocation metadata", 
                        user_id=user_id, error=str(e))
            raise