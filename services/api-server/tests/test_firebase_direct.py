#!/usr/bin/env python3

"""
Direct Firebase authentication tests using actual credentials

This test directly uses the Firebase credentials to test real authentication
functionality without mocking complex dependencies.
"""

import unittest
import asyncio
import os
import json
import firebase_admin
from unittest.mock import patch

# Professional package imports - no sys.path manipulation needed!

# Set up Firebase credentials path
os.environ["FIREBASE_CREDENTIALS_PATH"] = "/home/goma/timemachine-storage-api/services/api-server/app/secrets/firebase-key.json"

class TestFirebaseDirectIntegration(unittest.TestCase):
    """Direct Firebase integration tests"""
    
    def setUp(self):
        """Set up test fixtures"""
        # Clean up any existing Firebase apps
        try:
            firebase_admin.delete_app(firebase_admin.get_app())
        except:
            pass
    
    def tearDown(self):
        """Clean up after tests"""
        try:
            firebase_admin.delete_app(firebase_admin.get_app())
        except:
            pass

    def test_firebase_credentials_valid(self):
        """Test that Firebase credentials are valid and can initialize the app"""
        from auth import FirebaseAuth
        
        # This should initialize Firebase without errors
        firebase_auth = FirebaseAuth()
        self.assertIsNotNone(firebase_auth)
        
        # Check that Firebase app was initialized
        app = firebase_admin.get_app()
        self.assertIsNotNone(app)
        
        # Check project ID matches expected
        self.assertEqual(app.project_id, "timetree-2f1dc")

    def test_firebase_credentials_structure(self):
        """Test Firebase credentials file has correct structure"""
        cred_path = "/home/goma/timemachine-storage-api/services/api-server/app/secrets/firebase-key.json"
        
        with open(cred_path, 'r') as f:
            cred_data = json.load(f)
        
        # Check required fields
        required_fields = [
            'type', 'project_id', 'private_key_id', 'private_key',
            'client_email', 'client_id', 'auth_uri', 'token_uri',
            'auth_provider_x509_cert_url'
        ]
        
        for field in required_fields:
            self.assertIn(field, cred_data, f"Required field '{field}' missing from credentials")
        
        # Check specific values
        self.assertEqual(cred_data['type'], 'service_account')
        self.assertEqual(cred_data['project_id'], 'timetree-2f1dc')
        self.assertTrue(cred_data['client_email'].endswith('@timetree-2f1dc.iam.gserviceaccount.com'))

    @patch('firebase_admin.auth.verify_id_token')
    async def test_token_verification_flow(self, mock_verify):
        """Test the complete token verification flow"""
        # Mock a successful token verification
        mock_verify.return_value = {
            'uid': 'direct-test-user-123',
            'email': 'directtest@example.com',
            'email_verified': True,
            'name': 'Direct Test User',
            'picture': 'https://example.com/photo.jpg'
        }
        
        from auth import FirebaseAuth
        firebase_auth = FirebaseAuth()
        
        # Test token verification
        result = await firebase_auth.verify_token("Bearer mock-token-123")
        
        # Verify the response
        self.assertEqual(result.uid, 'direct-test-user-123')
        self.assertEqual(result.email, 'directtest@example.com')
        self.assertTrue(result.email_verified)
        self.assertEqual(result.name, 'Direct Test User')
        self.assertEqual(result.picture, 'https://example.com/photo.jpg')
        
        # Verify the mock was called correctly
        mock_verify.assert_called_once_with('mock-token-123')

    def test_response_models_compatibility(self):
        """Test that response models are compatible with Firebase data"""
        from timemachine_shared import AuthTokenResponse
        
        # Test with typical Firebase auth data
        firebase_data = {
            'uid': 'firebase-user-456',
            'email': 'firebase@example.com',
            'email_verified': True,
            'name': 'Firebase User',
            'picture': 'https://lh3.googleusercontent.com/a/default-user',
            'iss': 'https://securetoken.google.com/timetree-2f1dc',
            'aud': 'timetree-2f1dc',
            'auth_time': 1640995200,
            'user_id': 'firebase-user-456',
            'sub': 'firebase-user-456',
            'iat': 1640995200,
            'exp': 1640998800,
            'firebase': {
                'identities': {
                    'email': ['firebase@example.com']
                },
                'sign_in_provider': 'password'
            }
        }
        
        # Should be able to create AuthTokenResponse from this data
        response = AuthTokenResponse(
            uid=firebase_data['uid'],
            email=firebase_data['email'],
            email_verified=firebase_data['email_verified'],
            name=firebase_data.get('name'),
            picture=firebase_data.get('picture')
        )
        
        self.assertEqual(response.uid, 'firebase-user-456')
        self.assertEqual(response.email, 'firebase@example.com')
        self.assertTrue(response.email_verified)
        self.assertEqual(response.name, 'Firebase User')

    def test_environment_handling(self):
        """Test environment variable handling for Firebase credentials"""
        # Test that the correct environment variable is used
        expected_path = "/home/goma/timemachine-storage-api/services/api-server/app/secrets/firebase-key.json"
        actual_path = os.getenv("FIREBASE_CREDENTIALS_PATH", "/app/secrets/firebase-key.json")
        
        self.assertEqual(actual_path, expected_path)
        
        # Test that the file exists at this path
        self.assertTrue(os.path.exists(actual_path), f"Firebase credentials not found at {actual_path}")

    def test_firebase_project_configuration(self):
        """Test Firebase project configuration"""
        from auth import FirebaseAuth
        
        firebase_auth = FirebaseAuth()
        app = firebase_admin.get_app()
        
        # Test project configuration
        self.assertEqual(app.project_id, "timetree-2f1dc")
        
        # Test that we can access Firestore (this confirms full Firebase setup)
        try:
            from firebase_admin import firestore
            db = firestore.client()
            self.assertIsNotNone(db)
        except Exception as e:
            self.fail(f"Failed to initialize Firestore client: {e}")


class TestStorageModelValidation(unittest.TestCase):
    """Test storage-related model validation with byte values"""
    
    def test_quota_bytes_validation(self):
        """Test quota bytes validation with real byte values"""
        from timemachine_shared import StorageAllocationRequest
        from pydantic import ValidationError
        
        # Test valid quota sizes in bytes
        valid_quotas = [
            53687091200,    # 50 GiB (minimum)
            268435456000,   # 250 GiB (common)
            536870912000,   # 500 GiB
            1073741824000,  # 1 TiB (maximum)
        ]
        
        for quota in valid_quotas:
            request = StorageAllocationRequest(
                quota_bytes=quota,
                password="test-password"
            )
            self.assertEqual(request.quota_bytes, quota)
        
        # Test invalid quotas (too small)
        with self.assertRaises(ValidationError):
            StorageAllocationRequest(
                quota_bytes=1073741824,  # 1 GiB (too small)
                password="test-password" 
            )
        
        # Test invalid quotas (too large)
        with self.assertRaises(ValidationError):
            StorageAllocationRequest(
                quota_bytes=2147483648000,  # 2 TiB (too large)
                password="test-password"
            )

    def test_response_model_byte_handling(self):
        """Test response models handle byte values correctly"""
        from timemachine_shared import AllocationResult, UsageResult
        
        # Test AllocationResult with byte values
        allocation = AllocationResult(
            success=True,
            user_id="byte-test-user",
            quota_bytes=268435456000,  # 250 GiB
            directory="/storage/byte-test-user"
        )
        
        self.assertEqual(allocation.quota_bytes, 268435456000)
        
        # Test UsageResult with byte values
        usage = UsageResult(
            used_bytes=134217728000,   # 125 GiB
            quota_bytes=268435456000,  # 250 GiB
            usage_percent=50.0
        )
        
        self.assertEqual(usage.used_bytes, 134217728000)
        self.assertEqual(usage.quota_bytes, 268435456000)
        self.assertEqual(usage.usage_percent, 50.0)


def run_async_test(coro):
    """Helper to run async tests"""
    loop = asyncio.new_event_loop()
    asyncio.set_event_loop(loop)
    try:
        return loop.run_until_complete(coro)
    finally:
        loop.close()


if __name__ == '__main__':
    print("🔥 Running Direct Firebase Integration Tests")
    print("=" * 60)
    
    # Create test suite for sync tests
    sync_suite = unittest.TestLoader().loadTestsFromTestCase(TestFirebaseDirectIntegration)
    sync_suite.addTests(unittest.TestLoader().loadTestsFromTestCase(TestStorageModelValidation))
    
    # Run sync tests
    runner = unittest.TextTestRunner(verbosity=2)
    sync_result = runner.run(sync_suite)
    
    print("\n🚀 Running Async Firebase Tests")
    print("-" * 40)
    
    # Run async test manually
    async_passed = 0
    async_total = 1
    
    try:
        print("Running test_token_verification_flow...", end=' ')
        test_instance = TestFirebaseDirectIntegration()
        test_instance.setUp()
        run_async_test(test_instance.test_token_verification_flow())
        test_instance.tearDown()
        print("✅ PASSED")
        async_passed += 1
    except Exception as e:
        print(f"❌ FAILED: {e}")
    
    print("\n" + "=" * 60)
    print(f"📊 Direct Firebase Integration Test Results:")
    print(f"Sync Tests: {sync_result.testsRun - len(sync_result.failures) - len(sync_result.errors)}/{sync_result.testsRun} passed")
    print(f"Async Tests: {async_passed}/{async_total} passed")
    print(f"Total: {sync_result.testsRun - len(sync_result.failures) - len(sync_result.errors) + async_passed}/{sync_result.testsRun + async_total} passed")
    
    if sync_result.failures:
        print(f"\n❌ Test Failures: {len(sync_result.failures)}")
        for test, traceback in sync_result.failures:
            print(f"  - {test}")
    
    if sync_result.errors:
        print(f"\n💥 Test Errors: {len(sync_result.errors)}")
        for test, traceback in sync_result.errors:
            print(f"  - {test}")
    
    total_failures = len(sync_result.failures) + len(sync_result.errors) + (async_total - async_passed)
    exit_code = 0 if total_failures == 0 else 1
    
    print(f"\n🏁 Direct Firebase Tests {'PASSED' if exit_code == 0 else 'FAILED'}")
    exit(exit_code)