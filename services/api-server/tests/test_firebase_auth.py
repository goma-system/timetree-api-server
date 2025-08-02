#!/usr/bin/env python3

"""
Comprehensive tests for Firebase authentication functionality

Tests the Firebase auth integration, token verification, and API endpoint security.
"""

import unittest
import asyncio
import os
from unittest.mock import Mock, patch, MagicMock
from fastapi import HTTPException
import firebase_admin
from firebase_admin import auth

# Professional package imports - no sys.path manipulation needed!

# Set up Firebase credentials path for testing
os.environ["FIREBASE_CREDENTIALS_PATH"] = "/home/goma/timemachine-storage-api/services/api-server/app/secrets/firebase-key.json"

class TestFirebaseAuth(unittest.TestCase):
    """Test cases for Firebase authentication functionality"""
    
    def setUp(self):
        """Set up test fixtures"""
        # Reset Firebase app state for clean tests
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

    def test_firebase_auth_initialization(self):
        """Test Firebase auth class initializes correctly with credentials"""
        # Import here to avoid import-time initialization
        from auth import FirebaseAuth
        
        # Should initialize without errors
        firebase_auth = FirebaseAuth()
        self.assertIsNotNone(firebase_auth)
        
        # Should have initialized Firebase app
        try:
            app = firebase_admin.get_app()
            self.assertIsNotNone(app)
        except:
            self.fail("Firebase app was not initialized")

    def test_firebase_credentials_file_exists(self):
        """Test that Firebase credentials file exists and is readable"""
        cred_path = "/home/goma/timemachine-storage-api/services/api-server/app/secrets/firebase-key.json"
        
        self.assertTrue(os.path.exists(cred_path), 
                       f"Firebase credentials file not found at {cred_path}")
        
        # Should be able to read the file
        with open(cred_path, 'r') as f:
            content = f.read()
            self.assertIn('service_account', content)
            self.assertIn('private_key', content)
            self.assertIn('client_email', content)

    @patch('firebase_admin.auth.verify_id_token')
    async def test_valid_token_verification(self, mock_verify):
        """Test successful token verification"""
        # Mock valid token response
        mock_verify.return_value = {
            'uid': 'test-user-123',
            'email': 'test@example.com',
            'email_verified': True,
            'name': 'Test User',
            'picture': 'https://example.com/photo.jpg'
        }
        
        from auth import FirebaseAuth
        firebase_auth = FirebaseAuth()
        
        # Test token verification
        result = await firebase_auth.verify_token("Bearer valid-token-123")
        
        self.assertEqual(result.uid, 'test-user-123')
        self.assertEqual(result.email, 'test@example.com')
        self.assertTrue(result.email_verified)
        self.assertEqual(result.name, 'Test User')
        self.assertEqual(result.picture, 'https://example.com/photo.jpg')
        
        # Verify the auth.verify_id_token was called with correct token
        mock_verify.assert_called_once_with('valid-token-123')

    async def test_invalid_token_format(self):
        """Test invalid token format handling"""
        from auth import FirebaseAuth
        firebase_auth = FirebaseAuth()
        
        # Test invalid format (missing Bearer prefix)
        with self.assertRaises(HTTPException) as context:
            await firebase_auth.verify_token("invalid-format-token")
        
        self.assertEqual(context.exception.status_code, 401)
        self.assertIn("Invalid authorization header format", str(context.exception.detail))

    @patch('firebase_admin.auth.verify_id_token')
    async def test_expired_token_handling(self, mock_verify):
        """Test expired token handling"""
        # Mock expired token exception
        mock_verify.side_effect = firebase_admin.auth.ExpiredIdTokenError("Token expired")
        
        from auth import FirebaseAuth
        firebase_auth = FirebaseAuth()
        
        with self.assertRaises(HTTPException) as context:
            await firebase_auth.verify_token("Bearer expired-token")
        
        self.assertEqual(context.exception.status_code, 401)
        self.assertIn("Invalid Firebase token", str(context.exception.detail))

    @patch('firebase_admin.auth.verify_id_token')
    async def test_invalid_token_handling(self, mock_verify):
        """Test invalid token handling"""
        # Mock invalid token exception
        mock_verify.side_effect = firebase_admin.auth.InvalidIdTokenError("Invalid token")
        
        from auth import FirebaseAuth
        firebase_auth = FirebaseAuth()
        
        with self.assertRaises(HTTPException) as context:
            await firebase_auth.verify_token("Bearer invalid-token")
        
        self.assertEqual(context.exception.status_code, 401)
        self.assertIn("Invalid Firebase token", str(context.exception.detail))

    def test_response_model_creation(self):
        """Test AuthTokenResponse model creation and validation"""
        from timemachine_shared import AuthTokenResponse
        
        # Test successful model creation
        response = AuthTokenResponse(
            uid="test-123",
            email="test@example.com",
            email_verified=True,
            name="Test User",
            picture="https://example.com/pic.jpg"
        )
        
        self.assertEqual(response.uid, "test-123")
        self.assertEqual(response.email, "test@example.com")
        self.assertTrue(response.email_verified)
        self.assertEqual(response.name, "Test User")
        self.assertEqual(response.picture, "https://example.com/pic.jpg")

    def test_response_model_minimal_data(self):
        """Test AuthTokenResponse with minimal required data"""
        from timemachine_shared import AuthTokenResponse
        
        # Test with only required fields
        response = AuthTokenResponse(
            uid="test-123",
            email="test@example.com"
        )
        
        self.assertEqual(response.uid, "test-123")
        self.assertEqual(response.email, "test@example.com")
        self.assertFalse(response.email_verified)  # Should default to False
        self.assertIsNone(response.name)  # Should default to None
        self.assertIsNone(response.picture)  # Should default to None

    def test_firebase_app_singleton_behavior(self):
        """Test that Firebase app is initialized as singleton"""
        from auth import FirebaseAuth
        
        # Create multiple instances
        auth1 = FirebaseAuth()
        auth2 = FirebaseAuth()
        
        # Should both reference the same Firebase app
        app1 = firebase_admin.get_app()
        app2 = firebase_admin.get_app()
        
        self.assertEqual(app1, app2)

class TestFirebaseIntegration(unittest.TestCase):
    """Integration tests for Firebase with API endpoints"""
    
    def setUp(self):
        """Set up test fixtures"""
        try:
            firebase_admin.delete_app(firebase_admin.get_app())
        except:
            pass

    @patch('firebase_admin.auth.verify_id_token')
    async def test_get_current_user_dependency(self, mock_verify):
        """Test the get_current_user FastAPI dependency"""
        # Mock valid token response
        mock_verify.return_value = {
            'uid': 'dependency-test-123',
            'email': 'dependency@example.com',
            'email_verified': True
        }
        
        from auth import get_current_user
        
        # Test the dependency function
        result = await get_current_user("Bearer test-token")
        
        self.assertEqual(result.uid, 'dependency-test-123')
        self.assertEqual(result.email, 'dependency@example.com')
        self.assertTrue(result.email_verified)

    def test_environment_variable_handling(self):
        """Test Firebase credentials path environment variable handling"""
        # Test default path
        original_env = os.environ.get("FIREBASE_CREDENTIALS_PATH")
        
        # Remove environment variable to test default
        if "FIREBASE_CREDENTIALS_PATH" in os.environ:
            del os.environ["FIREBASE_CREDENTIALS_PATH"]
        
        try:
            from auth import FirebaseAuth
            # This should use the default path /app/secrets/firebase-key.json
            # but since that doesn't exist, it should raise an error
            with self.assertRaises(RuntimeError):
                FirebaseAuth()
        finally:
            # Restore original environment
            if original_env:
                os.environ["FIREBASE_CREDENTIALS_PATH"] = original_env


def run_async_test(coro):
    """Helper to run async tests"""
    loop = asyncio.new_event_loop()
    asyncio.set_event_loop(loop)
    try:
        return loop.run_until_complete(coro)
    finally:
        loop.close()


if __name__ == '__main__':
    print("🔥 Running Firebase Authentication Tests")
    print("=" * 50)
    
    # Create test suite
    suite = unittest.TestSuite()
    
    # Add sync tests
    suite.addTest(TestFirebaseAuth('test_firebase_auth_initialization'))
    suite.addTest(TestFirebaseAuth('test_firebase_credentials_file_exists'))
    suite.addTest(TestFirebaseAuth('test_response_model_creation'))
    suite.addTest(TestFirebaseAuth('test_response_model_minimal_data'))
    suite.addTest(TestFirebaseAuth('test_firebase_app_singleton_behavior'))
    suite.addTest(TestFirebaseIntegration('test_environment_variable_handling'))
    
    # Run sync tests
    runner = unittest.TextTestRunner(verbosity=2)
    sync_result = runner.run(suite)
    
    print("\n🚀 Running Async Firebase Tests")
    print("-" * 30)
    
    # Run async tests manually
    async_tests = [
        ('test_valid_token_verification', TestFirebaseAuth().test_valid_token_verification),
        ('test_invalid_token_format', TestFirebaseAuth().test_invalid_token_format),
        ('test_expired_token_handling', TestFirebaseAuth().test_expired_token_handling),
        ('test_invalid_token_handling', TestFirebaseAuth().test_invalid_token_handling),
        ('test_get_current_user_dependency', TestFirebaseIntegration().test_get_current_user_dependency),
    ]
    
    async_passed = 0
    async_total = len(async_tests)
    
    for test_name, test_coro in async_tests:
        try:
            print(f"Running {test_name}...", end=' ')
            run_async_test(test_coro())
            print("✅ PASSED")
            async_passed += 1
        except Exception as e:
            print(f"❌ FAILED: {e}")
    
    print("\n" + "=" * 50)
    print(f"📊 Test Results Summary:")
    print(f"Sync Tests: {sync_result.testsRun - len(sync_result.failures) - len(sync_result.errors)}/{sync_result.testsRun} passed")
    print(f"Async Tests: {async_passed}/{async_total} passed")
    print(f"Total: {sync_result.testsRun - len(sync_result.failures) - len(sync_result.errors) + async_passed}/{sync_result.testsRun + async_total} passed")
    
    if sync_result.failures:
        print(f"\n❌ Sync Test Failures: {len(sync_result.failures)}")
        for test, traceback in sync_result.failures:
            print(f"  - {test}: {traceback}")
    
    if sync_result.errors:
        print(f"\n💥 Sync Test Errors: {len(sync_result.errors)}")
        for test, traceback in sync_result.errors:
            print(f"  - {test}: {traceback}")
    
    total_failures = len(sync_result.failures) + len(sync_result.errors) + (async_total - async_passed)
    exit_code = 0 if total_failures == 0 else 1
    
    print(f"\n🏁 Firebase Authentication Tests {'PASSED' if exit_code == 0 else 'FAILED'}")
    exit(exit_code)