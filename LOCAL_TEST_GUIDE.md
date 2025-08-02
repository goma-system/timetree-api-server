# Local Testing Guide for Time Machine Storage API

This guide explains how to run and test the Time Machine Storage API locally without Docker.

## Prerequisites

- Python 3.11+ installed
- Redis server (optional, for full functionality)
- Firebase credentials file (for authentication features)

## Setup Instructions

### 1. Create Virtual Environment

```bash
cd /home/goma/timemachine-storage-api
python3 -m venv venv-test
source venv-test/bin/activate
```

### 2. Install Dependencies

#### API Server
```bash
cd services/api-server
pip install -r requirements.txt
```

#### CLI Executor
```bash
cd services/cli-executor
pip install -r requirements.txt
```

### 3. Configure Environment Variables

#### API Server (.env file)
Create `services/api-server/.env`:
```env
# Environment
TM_ENVIRONMENT=development
TM_DEBUG=true
TM_LOG_LEVEL=DEBUG
TM_LOG_FORMAT=text

# Firebase (optional for testing)
TM_FIREBASE_CREDENTIALS_PATH=./app/secrets/firebase-key.json

# Redis (optional)
REDIS_URL=redis://localhost:6379

# Static node configuration
STATIC_NODE_CONFIG='{"node-001": {"hostname": "storage-node-001.local", "max_users": 1000, "capacity_bytes": 107374182400}}'
```

#### CLI Executor Environment
```bash
export NODE_ID=node-001
export CEPHFS_PATH=/tmp/test-cephfs  # or actual CephFS mount point
```

## Running Tests

### API Server Tests
```bash
cd services/api-server
source ../../venv-test/bin/activate
python test_local.py
```

Expected output:
```
=== Time Machine Storage API Local Test ===

Testing imports...
✓ Config module imported successfully
✓ Settings loaded: development environment
✓ Logging config module imported successfully
✓ Auth module imported successfully
✓ Exceptions module imported successfully
✓ Storage service module imported successfully
✓ Firestore client module imported successfully
✓ Node selector module imported successfully
✓ Main FastAPI app imported successfully

Testing basic functionality...
✓ Node selector initialized
✓ Configuration loaded: port=8000, debug=True
✓ Logging configured successfully

Testing API endpoints...
✓ FastAPI app created successfully
✓ Available routes: /openapi.json, /docs, /docs/oauth2-redirect, /redoc, /health...
✓ OpenAPI schema generated: Time Machine Storage API

Total: 3/3 tests passed
```

### CLI Executor Tests
```bash
cd services/cli-executor
source ../../venv-test/bin/activate
python test_local.py
```

## Running the Services

### Start API Server
```bash
cd services/api-server
./run_local.sh
# or manually:
uvicorn app.main:app --reload --host 0.0.0.0 --port 8000
```

Access:
- API: http://localhost:8000
- Docs: http://localhost:8000/docs
- Health: http://localhost:8000/health

### Start CLI Executor
```bash
cd services/cli-executor
export NODE_ID=node-001
export CEPHFS_PATH=/path/to/cephfs
uvicorn main:app --reload --host 0.0.0.0 --port 8001
```

## Key Improvements Implemented

### 1. **Lazy Initialization**
- Firebase and Firestore clients initialize only when needed
- Prevents import-time failures when credentials are missing

### 2. **Optional Dependencies**
- Redis connection is optional (features degrade gracefully)
- Firebase authentication can be disabled for testing

### 3. **Environment-based Configuration**
- Pydantic Settings for type-safe configuration
- Support for .env files with python-dotenv
- Environment-specific settings (dev/staging/prod)

### 4. **Connection Pooling**
- HTTP connection reuse for better performance
- Configurable timeouts and limits

### 5. **Comprehensive Error Handling**
- Hierarchical exception classes
- Proper error context and logging
- Graceful degradation when services unavailable

## Testing Without External Dependencies

To test without Redis:
- The system will log warnings but continue working
- Task queue features will be disabled

To test without Firebase:
- Authentication endpoints will return errors
- Other endpoints remain functional

To test without CephFS:
- CLI executor will fail to initialize
- Use a temporary directory for basic testing

## Common Issues and Solutions

### Issue: Redis connection failed
**Solution**: Either install/start Redis or ignore the warning (non-critical)

### Issue: Firebase credentials not found
**Solution**: Either provide credentials or test non-auth endpoints only

### Issue: Static node config missing
**Solution**: Ensure STATIC_NODE_CONFIG env var is set in .env

### Issue: Import errors
**Solution**: Ensure you're in the virtual environment and dependencies are installed

## Architecture Notes

The improved architecture supports:
- Monorepo structure with shared packages
- Service isolation (API server vs CLI executor)
- Clean dependency management
- Type safety with Pydantic models
- Async/await patterns throughout
- Proper resource cleanup

## Next Steps

1. Set up integration tests between services
2. Add mock implementations for testing
3. Create Docker Compose for local development
4. Implement health check monitoring
5. Add performance benchmarks