# Time Machine Storage API

A **clean microservices architecture** for providing Time Machine backup storage on k3s clusters.

## 🏗️ Architecture

```
┌─────────────────┐      HTTP API       ┌─────────────────┐
│   API Server    │ ──────────────────▶ │  CLI Executor   │
│   (3 Replicas)  │  POST /allocate     │   (DaemonSet)   │
│   Unprivileged  │  GET /usage         │   Privileged    │
│                 │  DELETE /cleanup    │                 │
└─────────────────┘                     └─────────────────┘
         │                                        │
         ▼ Metadata                              ▼ System Operations
   ┌─────────────┐                         ┌─────────────┐
   │  Firestore  │                         │   CephFS    │
   │  (Database) │                         │ (Storage)   │
   └─────────────┘                         └─────────────┘
```

### Services

- **API Server**: Unprivileged FastAPI service handling user requests
- **CLI Executor**: Privileged service performing system operations  
- **Shared Modules**: Common code (models, database client, node selector)

## 🚀 Quick Start

### 1. Build Services
```bash
cd services
./build.sh
```

### 2. Deploy to k3s
```bash
kubectl apply -f services/k3s/
```

### 3. Verify Deployment
```bash
kubectl get pods -n timemachine-storage
```

## 📁 Project Structure

```
timemachine-storage-api/
├── services/
│   ├── api-server/          # Unprivileged FastAPI service
│   ├── cli-executor/        # Privileged system operations
│   ├── k3s/                 # Kubernetes manifests
│   └── build.sh             # Build script
├── shared/                  # Common modules
│   ├── models.py           # Pydantic models
│   ├── firestore_client.py # Database client
│   └── node_selector.py    # Node assignment logic
├── scripts/                 # Utility scripts
└── legacy/                  # Old implementation (for reference)
```

## 🔐 Security Model

### Privilege Separation
- **API Server**: `runAsNonRoot: true`, no system access
- **CLI Executor**: `privileged: true`, only for CephFS/Samba operations
- **Clear boundaries**: HTTP API prevents privilege escalation

### Authentication
- Firebase Admin SDK for user authentication
- JWT token validation on all endpoints

## 🛠️ API Endpoints

### Storage Management
```bash
# Allocate storage
POST /api/v1/storage/allocate
{
  "quota_gb": 250,
  "password": "secure_password"
}

# Get storage info
GET /api/v1/storage/info

# Get usage statistics  
GET /api/v1/storage/usage

# Clean up storage
DELETE /api/v1/storage
```

### Health Checks
```bash
# API Server health
GET /health

# CLI Executor health (per node)
GET http://node-name:8001/health
```

## ⚙️ Configuration

### Environment Variables
- `CEPHFS_PATH`: CephFS mount path (default: `/mnt/cephfs`)
- `CLI_EXECUTOR_PORT`: CLI executor HTTP port (default: `8001`)
- `FIREBASE_CREDENTIALS_PATH`: Firebase service account key path

### Node Configuration
Update node configuration via ConfigMap:
```bash
kubectl edit configmap node-config -n timemachine-storage
```

Example configuration:
```json
{
  "samba-node-1": {
    "hostname": "samba-node1.storage.local",
    "max_users": 1000
  },
  "samba-node-2": {
    "hostname": "samba-node2.storage.local", 
    "max_users": 1500
  }
}
```

## 🔧 Development

### API Server (Unprivileged)
```bash
cd services/api-server
pip install -r requirements.txt
python -m app.main
```

### CLI Executor (Requires Privileged Access)
```bash
cd services/cli-executor  
pip install -r requirements.txt
sudo python main.py
```

## 📊 Monitoring

### Pod Status
```bash
kubectl get pods -n timemachine-storage -w
```

### Logs
```bash
# API Server logs
kubectl logs -f deployment/storage-api -n timemachine-storage

# CLI Executor logs (specific node)
kubectl logs -f daemonset/cli-executor -n timemachine-storage
```

### Resource Usage
```bash
kubectl top pods -n timemachine-storage
```

## 🔄 Migration

This project has been migrated from a hybrid architecture to clean microservices. See `MIGRATION.md` for details.

### Key Improvements
- ✅ **Clean service boundaries** with HTTP communication
- ✅ **Proper security model** with privilege separation
- ✅ **Independent scaling** of services
- ✅ **Simplified deployment** without Redis dependency
- ✅ **Better traceability** with HTTP request logging

## 📝 Documentation

For detailed information, see:
- `NEW-ARCHITECTURE.md` - Detailed architecture explanation
- `MIGRATION.md` - Migration guide from legacy system
- `ARCHITECTURE.md` - Original security model design

## 🛠️ Utility Scripts

### Node Configuration Management
```bash
# Update node configuration
./scripts/update-node-config.sh my-nodes.json

# Validate configuration
./scripts/validate-node-config.py my-nodes.json

# Apply changes (restart API pods)
kubectl rollout restart deployment/storage-api -n timemachine-storage
```

## 🤝 Contributing

1. Follow the security model - keep privileged operations in CLI executor only
2. Use HTTP communication between services
3. Add tests for new functionality
4. Update documentation for changes

## 📄 License

[Add your license information here]