# Setup Checklist for Time Machine Storage API

## Required Before Building

### 🔥 Firebase Setup (REQUIRED)
- [ ] Create Firebase project in [Firebase Console](https://console.firebase.google.com/)
- [ ] Enable Authentication service
- [ ] Enable Firestore Database
- [ ] Generate service account key:
  1. Go to Project Settings → Service Accounts
  2. Click "Generate new private key"
  3. Save as `services/api-server/app/secrets/firebase-key.json`
- [ ] Configure Firestore security rules (if needed)

### 📁 Directory Structure
Create required directories:
```bash
mkdir -p services/api-server/app/secrets
mkdir -p services/cli-executor/logs
mkdir -p /tmp/test-cephfs  # For testing without real CephFS
```

### ⚙️ Environment Configuration
- [ ] Copy `.env.example` to `.env` in both services:
  ```bash
  cp services/api-server/.env.example services/api-server/.env
  cp services/cli-executor/.env.example services/cli-executor/.env
  ```
- [ ] Update `.env` files with your actual values

### 🗄️ Redis Server (OPTIONAL)
For full functionality, install Redis:
```bash
# Ubuntu/Debian
sudo apt update && sudo apt install redis-server
sudo systemctl start redis-server

# macOS with Homebrew
brew install redis
brew services start redis

# Docker
docker run -d -p 6379:6379 redis:alpine
```

### 🗃️ CephFS (OPTIONAL for CLI Executor)
For production or full testing:
- [ ] Mount CephFS at configured path (default: `/mnt/cephfs`)
- [ ] Ensure write permissions for the service user

For testing without CephFS:
- [ ] Create test directory: `mkdir -p /tmp/test-cephfs`
- [ ] Update `CEPHFS_PATH` in CLI executor `.env`

## Validation Commands

Test Firebase connection:
```bash
cd services/api-server
source ../../venv-test/bin/activate
python -c "from app.auth import get_firebase_auth; auth = get_firebase_auth(); print('Firebase OK')"
```

Test Redis connection:
```bash
redis-cli ping  # Should return "PONG"
```

Test configuration loading:
```bash
cd services/api-server
source ../../venv-test/bin/activate
python -c "from app.config import get_settings; s = get_settings(); print(f'Config OK: {s.environment}')"
```

## Minimum Configuration for Testing

If you want to test with minimal setup:

1. **Firebase**: Required for authentication endpoints
2. **Redis**: Optional (will show warnings but work)
3. **CephFS**: Optional for CLI executor (use temp directory)

## Security Notes

- Never commit `.env` files or `firebase-key.json` to version control
- Use different Firebase projects for dev/staging/prod
- Restrict Firebase service account permissions in production
- Configure CORS origins appropriately for your environment

## Next Steps After Setup

1. Run the test scripts to verify configuration
2. Start services in development mode
3. Test API endpoints
4. Verify service communication