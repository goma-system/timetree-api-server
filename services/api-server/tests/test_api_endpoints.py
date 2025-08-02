#!/usr/bin/env python3

"""
Integration tests for API endpoints with Firebase authentication

Tests the complete API flow including authentication, storage operations,
and error handling with the FastAPI application.
"""

import unittest
import asyncio
import os
import json
from unittest.mock import Mock, patch, AsyncMock, MagicMock
from fastapi.testclient import TestClient
from fastapi import HTTPException
import firebase_admin

# Professional package imports - no sys.path manipulation needed!

# Set up environment for testing
os.environ["FIREBASE_CREDENTIALS_PATH"] = "/home/goma/timemachine-storage-api/services/api-server/app/secrets/firebase-key.json"
os.environ["STATIC_NODE_CONFIG"] = json.dumps({
    "node1": {"hostname": "node1.test.local", "max_users": 10},
    "node2": {"hostname": "node2.test.local", "max_users": 15}
})
os.environ["REDIS_URL"] = "redis://localhost:6379"

class TestAPIEndpoints(unittest.TestCase):
    """Test cases for API endpoints with Firebase integration"""
    
    @classmethod
    def setUpClass(cls):
        """Set up test class - initialize app once"""
        # Reset Firebase app state
        try:
            firebase_admin.delete_app(firebase_admin.get_app())
        except:
            pass
    
    def setUp(self):
        """Set up test fixtures for each test"""
        # We'll mock the external dependencies for isolated testing
        pass
    
    def tearDown(self):
        """Clean up after each test"""
        pass

    @patch('shared.firestore_client.FirestoreClient')
    @patch('shared.node_selector.StaticNodeSelector')
    @patch('firebase_admin.auth.verify_id_token')
    def test_health_endpoint(self, mock_verify, mock_node_selector, mock_firestore):
        """Test health check endpoint (no auth required)"""
        # Mock the dependencies to avoid initialization issues
        mock_firestore.return_value.initialize = AsyncMock()
        mock_firestore.return_value.close = AsyncMock()
        
        # Import and create test client after mocking
        from main import app
        client = TestClient(app)
        
        # Test health endpoint
        response = client.get("/health")
        
        self.assertEqual(response.status_code, 200)
        data = response.json()
        self.assertEqual(data["status"], "healthy")
        self.assertEqual(data["service"], "api-server")

    @patch('shared.firestore_client.FirestoreClient')
    @patch('shared.node_selector.StaticNodeSelector')
    @patch('firebase_admin.auth.verify_id_token')
    def test_storage_allocation_with_valid_auth(self, mock_verify, mock_node_selector, mock_firestore):
        """Test storage allocation endpoint with valid authentication"""
        # Mock Firebase token verification
        mock_verify.return_value = {
            'uid': 'test-user-123',
            'email': 'test@example.com',
            'email_verified': True,
            'name': 'Test User'
        }
        
        # Mock storage service dependencies
        mock_firestore_instance = mock_firestore.return_value
        mock_firestore_instance.initialize = AsyncMock()
        mock_firestore_instance.close = AsyncMock()
        
        mock_node_selector_instance = mock_node_selector.return_value
        mock_node_selector_instance.assign_node_to_user.return_value = "node1"
        
        # Mock storage service allocation
        with patch('services.api-server.app.storage.StorageService') as mock_storage:
            mock_storage_instance = mock_storage.return_value
            mock_storage_instance.allocate_storage = AsyncMock()
            mock_storage_instance.allocate_storage.return_value = Mock(
                success=True,
                user_id='test-user-123',
                quota_bytes=268435456000,  # 250 GiB in bytes
                directory='/storage/test-user-123',
                node_id='node1',
                created_at='2025-01-01T00:00:00'
            )
            
            from main import app
            client = TestClient(app)
            
            # Test storage allocation request
            response = client.post(
                "/api/v1/storage/allocate",
                json={
                    "quota_bytes": 268435456000,  # 250 GiB in bytes
                    "password": "test-password"
                },
                headers={"Authorization": "Bearer valid-firebase-token"}
            )
            
            self.assertEqual(response.status_code, 200)
            data = response.json()
            
            # Verify response structure
            self.assertIn("smb_endpoint", data)
            self.assertIn("username", data)
            self.assertIn("quota_bytes", data)
            self.assertIn("created_at", data)
            self.assertIn("task_id", data)
            
            # Verify storage service was called correctly
            mock_storage_instance.allocate_storage.assert_called_once_with(
                user_id='test-user-123',
                quota_bytes=268435456000,
                password='test-password'
            )

    @patch('shared.firestore_client.FirestoreClient')
    @patch('shared.node_selector.StaticNodeSelector')
    def test_storage_allocation_without_auth(self, mock_node_selector, mock_firestore):
        """Test storage allocation endpoint without authentication"""
        # Mock the dependencies
        mock_firestore.return_value.initialize = AsyncMock()
        mock_firestore.return_value.close = AsyncMock()
        
        from main import app
        client = TestClient(app)
        
        # Test storage allocation request without auth header
        response = client.post(
            "/api/v1/storage/allocate",
            json={
                "quota_bytes": 268435456000,
                "password": "test-password"
            }
        )
        
        # Should return 422 for missing auth header
        self.assertEqual(response.status_code, 422)

    @patch('shared.firestore_client.FirestoreClient')
    @patch('shared.node_selector.StaticNodeSelector')
    @patch('firebase_admin.auth.verify_id_token')
    def test_storage_allocation_with_invalid_auth(self, mock_verify, mock_node_selector, mock_firestore):
        """Test storage allocation endpoint with invalid authentication"""
        # Mock Firebase token verification to raise exception
        mock_verify.side_effect = Exception("Invalid token")
        
        # Mock the dependencies
        mock_firestore.return_value.initialize = AsyncMock()
        mock_firestore.return_value.close = AsyncMock()
        
        from main import app
        client = TestClient(app)
        
        # Test storage allocation request with invalid auth
        response = client.post(
            "/api/v1/storage/allocate",
            json={
                "quota_bytes": 268435456000,
                "password": "test-password"
            },
            headers={"Authorization": "Bearer invalid-token"}
        )
        
        # Should return 401 for invalid token
        self.assertEqual(response.status_code, 401)

    @patch('shared.firestore_client.FirestoreClient')
    @patch('shared.node_selector.StaticNodeSelector')
    @patch('firebase_admin.auth.verify_id_token')
    def test_get_storage_info_with_auth(self, mock_verify, mock_node_selector, mock_firestore):
        """Test get storage info endpoint with valid authentication"""
        # Mock Firebase token verification
        mock_verify.return_value = {
            'uid': 'info-test-123',
            'email': 'info@example.com',
            'email_verified': True
        }
        
        # Mock storage service dependencies
        mock_firestore_instance = mock_firestore.return_value
        mock_firestore_instance.initialize = AsyncMock()
        mock_firestore_instance.close = AsyncMock()
        
        # Mock storage service get_storage_info
        with patch('services.api-server.app.storage.StorageService') as mock_storage:
            mock_storage_instance = mock_storage.return_value
            mock_storage_instance.get_storage_info = AsyncMock()
            mock_storage_instance.get_storage_info.return_value = Mock(
                smb_endpoint="smb://node1.test.local/info-test-123",
                username="info-test-123",
                node_id="node1",
                status="active",
                allocated_at="2025-01-01T00:00:00",
                display_name="Test User",
                subscription_id="sub_123",
                data_retention_end_date="2025-12-31T23:59:59"
            )
            
            from main import app
            client = TestClient(app)
            
            # Test get storage info request
            response = client.get(
                "/api/v1/storage/info",
                headers={"Authorization": "Bearer valid-firebase-token"}
            )
            
            self.assertEqual(response.status_code, 200)
            data = response.json()
            
            # Verify response structure
            self.assertEqual(data["smb_endpoint"], "smb://node1.test.local/info-test-123")
            self.assertEqual(data["username"], "info-test-123")
            self.assertEqual(data["node_id"], "node1")
            self.assertEqual(data["status"], "active")

    @patch('shared.firestore_client.FirestoreClient')
    @patch('shared.node_selector.StaticNodeSelector')
    @patch('firebase_admin.auth.verify_id_token')
    def test_get_storage_usage_with_auth(self, mock_verify, mock_node_selector, mock_firestore):
        """Test get storage usage endpoint with valid authentication"""
        # Mock Firebase token verification
        mock_verify.return_value = {
            'uid': 'usage-test-123',
            'email': 'usage@example.com',
            'email_verified': True
        }
        
        # Mock storage service dependencies
        mock_firestore_instance = mock_firestore.return_value
        mock_firestore_instance.initialize = AsyncMock()
        mock_firestore_instance.close = AsyncMock()
        
        # Mock storage service get_storage_usage
        with patch('services.api-server.app.storage.StorageService') as mock_storage:
            mock_storage_instance = mock_storage.return_value
            mock_storage_instance.get_storage_usage = AsyncMock()
            mock_storage_instance.get_storage_usage.return_value = Mock(
                used_bytes=134217728000,  # 125 GiB in bytes
                quota_bytes=268435456000,  # 250 GiB in bytes
                usage_percent=50.0,
                last_updated="2025-01-01T00:00:00"
            )
            
            from main import app
            client = TestClient(app)
            
            # Test get storage usage request
            response = client.get(
                "/api/v1/storage/usage",
                headers={"Authorization": "Bearer valid-firebase-token"}
            )
            
            self.assertEqual(response.status_code, 200)
            data = response.json()
            
            # Verify response structure
            self.assertEqual(data["used_bytes"], 134217728000)
            self.assertEqual(data["quota_bytes"], 268435456000)
            self.assertEqual(data["usage_percent"], 50.0)
            self.assertIn("last_updated", data)

    @patch('shared.firestore_client.FirestoreClient')
    @patch('shared.node_selector.StaticNodeSelector')
    @patch('firebase_admin.auth.verify_id_token')
    def test_cleanup_storage_with_auth(self, mock_verify, mock_node_selector, mock_firestore):
        """Test cleanup storage endpoint with valid authentication"""
        # Mock Firebase token verification
        mock_verify.return_value = {
            'uid': 'cleanup-test-123',
            'email': 'cleanup@example.com',
            'email_verified': True
        }
        
        # Mock storage service dependencies
        mock_firestore_instance = mock_firestore.return_value
        mock_firestore_instance.initialize = AsyncMock()
        mock_firestore_instance.close = AsyncMock()
        
        # Mock storage service cleanup_storage
        with patch('services.api-server.app.storage.StorageService') as mock_storage:
            mock_storage_instance = mock_storage.return_value
            mock_storage_instance.cleanup_storage = AsyncMock()
            mock_storage_instance.cleanup_storage.return_value = Mock(
                success=True,
                user_id='cleanup-test-123',
                removed_items=['/storage/cleanup-test-123'],
                cleanup_timestamp="2025-01-01T00:00:00"
            )
            
            from main import app
            client = TestClient(app)
            
            # Test cleanup storage request
            response = client.delete(
                "/api/v1/storage",
                headers={"Authorization": "Bearer valid-firebase-token"}
            )
            
            self.assertEqual(response.status_code, 200)
            data = response.json()
            
            # Verify response structure
            self.assertEqual(data["message"], "Storage cleanup completed")
            self.assertTrue(data["success"])
            self.assertEqual(data["user_id"], "cleanup-test-123")
            self.assertIn("cleanup_timestamp", data)

    def test_pydantic_models_validation(self):
        """Test that Pydantic models validate data correctly"""
        from timemachine_shared import StorageAllocationRequest, AuthTokenResponse, AllocationResult
        
        # Test StorageAllocationRequest validation
        valid_request = StorageAllocationRequest(
            quota_bytes=268435456000,  # 250 GiB
            password="test-password"
        )
        self.assertEqual(valid_request.quota_bytes, 268435456000)
        self.assertEqual(valid_request.password, "test-password")
        
        # Test AuthTokenResponse creation
        auth_response = AuthTokenResponse(
            uid="test-123",
            email="test@example.com",
            email_verified=True
        )
        self.assertEqual(auth_response.uid, "test-123")
        self.assertTrue(auth_response.email_verified)
        
        # Test AllocationResult creation
        allocation_result = AllocationResult(
            success=True,
            user_id="test-123",
            quota_bytes=268435456000,
            directory="/storage/test-123"
        )
        self.assertTrue(allocation_result.success)
        self.assertEqual(allocation_result.quota_bytes, 268435456000)


class TestAPIErrorHandling(unittest.TestCase):
    """Test error handling in API endpoints"""
    
    @patch('shared.firestore_client.FirestoreClient')
    @patch('shared.node_selector.StaticNodeSelector')
    @patch('firebase_admin.auth.verify_id_token')
    def test_storage_capacity_exception(self, mock_verify, mock_node_selector, mock_firestore):
        """Test storage capacity exception handling"""
        # Mock Firebase token verification
        mock_verify.return_value = {
            'uid': 'capacity-test-123',
            'email': 'capacity@example.com',
            'email_verified': True
        }
        
        # Mock storage service dependencies
        mock_firestore_instance = mock_firestore.return_value
        mock_firestore_instance.initialize = AsyncMock()
        mock_firestore_instance.close = AsyncMock()
        
        # Mock storage service to raise capacity exception
        from exceptions import StorageCapacityException
        
        with patch('services.api-server.app.storage.StorageService') as mock_storage:
            mock_storage_instance = mock_storage.return_value
            mock_storage_instance.allocate_storage = AsyncMock()
            mock_storage_instance.allocate_storage.side_effect = StorageCapacityException(
                "All storage nodes at maximum capacity"
            )
            
            from main import app
            client = TestClient(app)
            
            # Test storage allocation with capacity issue
            response = client.post(
                "/api/v1/storage/allocate",
                json={
                    "quota_bytes": 268435456000,
                    "password": "test-password"
                },
                headers={"Authorization": "Bearer valid-firebase-token"}
            )
            
            self.assertEqual(response.status_code, 503)  # Service Unavailable
            data = response.json()
            self.assertIn("capacity", data["detail"].lower())

    def test_quota_validation(self):
        """Test quota bytes validation in request models"""
        from timemachine_shared import StorageAllocationRequest
        from pydantic import ValidationError
        
        # Test minimum quota validation
        with self.assertRaises(ValidationError):
            StorageAllocationRequest(
                quota_bytes=1000,  # Too small (less than 50 GiB)
                password="test-password"
            )
        
        # Test maximum quota validation  
        with self.assertRaises(ValidationError):
            StorageAllocationRequest(
                quota_bytes=2147483648000,  # Too large (more than 1 TiB)
                password="test-password"
            )
        
        # Test valid quota
        valid_request = StorageAllocationRequest(
            quota_bytes=268435456000,  # 250 GiB - should be valid
            password="test-password"
        )
        self.assertEqual(valid_request.quota_bytes, 268435456000)


if __name__ == '__main__':
    print("🚀 Running API Endpoint Integration Tests")
    print("=" * 50)
    
    # Run all tests
    unittest.main(verbosity=2, exit=False)
    
    print(f"\n🏁 API Endpoint Tests Completed")