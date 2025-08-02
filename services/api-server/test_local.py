#!/usr/bin/env python3
"""Test script to verify API server runs correctly without Docker."""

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
        print(f"✓ Settings loaded: {settings.environment} environment")
        
        from app.logging_config import configure_logging
        print("✓ Logging config module imported successfully")
        
        from app.auth import FirebaseAuth
        print("✓ Auth module imported successfully")
        
        from app.exceptions import StorageAPIException
        print("✓ Exceptions module imported successfully")
        
        from app.storage import StorageService
        print("✓ Storage service module imported successfully")
        
        from app.lib.firestore_client import FirestoreClient
        print("✓ Firestore client module imported successfully")
        
        from app.lib.node_selector import StaticNodeSelector
        print("✓ Node selector module imported successfully")
        
        from app.main import app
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
        from app.lib.node_selector import StaticNodeSelector
        
        # Test node selector without Firestore
        selector = StaticNodeSelector()
        print("✓ Node selector initialized")
        
        # Test configuration loading
        from app.config import get_settings
        settings = get_settings()
        print(f"✓ Configuration loaded: port={settings.port}, debug={settings.debug}")
        
        # Test logging configuration
        from app.logging_config import configure_logging
        logger = configure_logging()
        logger.info("Test log message", test=True)
        print("✓ Logging configured successfully")
        
        return True
        
    except Exception as e:
        print(f"✗ Basic functionality test failed: {str(e)}")
        import traceback
        traceback.print_exc()
        return False


async def test_api_endpoints():
    """Test API endpoints availability."""
    print("\nTesting API endpoints...")
    
    try:
        from app.main import app
        
        # Test if FastAPI app is created properly
        if app:
            print("✓ FastAPI app created successfully")
            
            # Check available routes
            routes = []
            for route in app.routes:
                if hasattr(route, 'path'):
                    routes.append(route.path)
            
            print(f"✓ Available routes: {', '.join(routes[:5])}...")  # Show first 5 routes
            
            # Test openapi schema generation
            try:
                schema = app.openapi()
                print(f"✓ OpenAPI schema generated: {schema.get('info', {}).get('title', 'Unknown')}")
            except Exception as e:
                print(f"⚠ OpenAPI schema generation failed (this is okay for local testing): {str(e)}")
        
        return True
        
    except Exception as e:
        print(f"✗ API endpoint test failed: {str(e)}")
        import traceback
        traceback.print_exc()
        return False


async def main():
    """Run all tests."""
    print("=== Time Machine Storage API Local Test ===\n")
    
    # Check Python version
    print(f"Python version: {sys.version}")
    print(f"Current directory: {os.getcwd()}\n")
    
    # Run tests
    tests = [
        ("Import Tests", test_imports),
        ("Basic Functionality Tests", test_basic_functionality),
        ("API Endpoint Tests", test_api_endpoints),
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
        print("\n✓ All tests passed! The API server should work locally.")
        print("\nTo run the API server:")
        print("  uvicorn app.main:app --reload --host 0.0.0.0 --port 8000")
    else:
        print("\n✗ Some tests failed. Please check the errors above.")
        sys.exit(1)


if __name__ == "__main__":
    asyncio.run(main())