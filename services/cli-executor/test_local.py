#!/usr/bin/env python3
"""Test script to verify CLI executor runs correctly without Docker."""

import asyncio
import sys
import os
from dotenv import load_dotenv

# Add the current directory to Python path
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

# Load environment variables from .env file
load_dotenv()

async def test_imports():
    """Test all critical imports."""
    print("Testing imports...")
    
    try:
        from app.config import get_settings
        print("✓ Config module imported successfully")
        
        settings = get_settings()
        print(f"✓ Settings loaded: {settings.environment} environment, node_id={settings.node_id}")
        
        from app.logging_config import configure_logging
        print("✓ Logging config module imported successfully")
        
        from app.exceptions import CLIExecutorException
        print("✓ Exceptions module imported successfully")
        
        from app.lib.storage_operations import StorageOperations
        print("✓ Storage operations module imported successfully")
        
        from app.routers import health, storage
        print("✓ Router modules imported successfully")
        
        from main import app
        print("✓ Main FastAPI app imported successfully")
        
        return True
        
    except Exception as e:
        print(f"✗ Import failed: {str(e)}")
        import traceback
        traceback.print_exc()
        return False


async def test_basic_functionality():
    """Test basic functionality without external dependencies."""
    print("\nTesting basic functionality...")
    
    try:
        from app.config import get_settings
        
        # Test configuration loading
        settings = get_settings()
        print(f"✓ Configuration loaded: port={settings.port}, debug={settings.debug}")
        
        # Test logging configuration
        from app.logging_config import configure_logging
        logger = configure_logging()
        logger.info("Test log message", test=True)
        print("✓ Logging configured successfully")
        
        # Test storage operations initialization (may fail if CephFS not mounted)
        from app.lib.storage_operations import StorageOperations
        try:
            storage_ops = StorageOperations()
            print("✓ Storage operations initialized (CephFS path accessible)")
        except Exception as e:
            print(f"⚠ Storage operations initialization failed (expected if CephFS not mounted): {str(e)}")
            # This is expected in local environment without CephFS
        
        return True
        
    except Exception as e:
        print(f"✗ Basic functionality test failed: {str(e)}")
        import traceback
        traceback.print_exc()
        return False


async def test_api_structure():
    """Test API structure."""
    print("\nTesting API structure...")
    
    try:
        from main import app
        
        # Test if FastAPI app is created properly
        if app:
            print("✓ FastAPI app created successfully")
            
            # Check available routes
            routes = []
            for route in app.routes:
                if hasattr(route, 'path'):
                    routes.append(route.path)
            
            print(f"✓ Available routes: {', '.join(routes[:5])}...")
            
            # Verify critical endpoints exist
            critical_endpoints = ['/health', '/allocate', '/cleanup/{user_id}', '/usage/{user_id}']
            for endpoint in critical_endpoints:
                if any(endpoint in route for route in routes):
                    print(f"✓ Critical endpoint exists: {endpoint}")
            
            # Test openapi schema generation
            try:
                schema = app.openapi()
                print(f"✓ OpenAPI schema generated: {schema.get('info', {}).get('title', 'Unknown')}")
            except Exception as e:
                print(f"⚠ OpenAPI schema generation failed (this is okay for local testing): {str(e)}")
        
        return True
        
    except Exception as e:
        print(f"✗ API structure test failed: {str(e)}")
        import traceback
        traceback.print_exc()
        return False


async def test_validation():
    """Test input validation."""
    print("\nTesting input validation...")
    
    try:
        from app.routers.storage import AllocationRequest
        from pydantic import ValidationError
        
        # Test valid request
        try:
            valid_request = AllocationRequest(
                user_id="test_user",
                quota_bytes=1073741824,  # 1GB
                password="testpass123"
            )
            print("✓ Valid allocation request accepted")
        except ValidationError as e:
            print(f"✗ Valid request rejected: {e}")
            return False
        
        # Test invalid user_id
        try:
            AllocationRequest(
                user_id="",
                quota_bytes=1073741824,
                password="testpass123"
            )
            print("✗ Empty user_id should be rejected")
            return False
        except ValidationError:
            print("✓ Empty user_id properly rejected")
        
        # Test invalid quota
        try:
            AllocationRequest(
                user_id="test_user",
                quota_bytes=-1,
                password="testpass123"
            )
            print("✗ Negative quota should be rejected")
            return False
        except ValidationError:
            print("✓ Negative quota properly rejected")
        
        return True
        
    except Exception as e:
        print(f"✗ Validation test failed: {str(e)}")
        return False


async def main():
    """Run all tests."""
    print("=== CLI Executor Local Test ===\n")
    
    # Check Python version
    print(f"Python version: {sys.version}")
    print(f"Current directory: {os.getcwd()}\n")
    
    # Set test environment variables
    os.environ.setdefault('CE_NODE_ID', 'test-node-001')
    os.environ.setdefault('CE_CEPHFS_PATH', '/tmp/test-cephfs')
    os.environ.setdefault('CE_ENVIRONMENT', 'development')
    
    # Run tests
    tests = [
        ("Import Tests", test_imports),
        ("Basic Functionality Tests", test_basic_functionality),
        ("API Structure Tests", test_api_structure),
        ("Validation Tests", test_validation),
    ]
    
    results = []
    for test_name, test_func in tests:
        result = await test_func()
        results.append((test_name, result))
    
    # Summary
    print("\n=== Test Summary ===")
    passed = sum(1 for _, result in results if result)
    total = len(results)
    
    for test_name, result in results:
        status = "PASSED" if result else "FAILED"
        print(f"{test_name}: {status}")
    
    print(f"\nTotal: {passed}/{total} tests passed")
    
    if passed == total:
        print("\n✓ All tests passed! The CLI executor should work locally.")
        print("\nTo run the CLI executor:")
        print("  ./start.sh")
        print("  # or manually:")
        print("  export CE_NODE_ID=node-001")
        print("  export CE_CEPHFS_PATH=/path/to/cephfs")
        print("  uvicorn main:app --host 0.0.0.0 --port 8001 --reload")
    else:
        print("\n✗ Some tests failed. Please check the errors above.")
        sys.exit(1)


if __name__ == "__main__":
    asyncio.run(main())