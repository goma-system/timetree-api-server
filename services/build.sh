#!/bin/bash

set -e

echo "Building Time Machine Storage API services..."

# Build API Server
echo "Building API Server..."
cd api-server
docker build -t timemachine-api-server:latest .
cd ..

# Build CLI Executor
echo "Building CLI Executor..."
cd cli-executor
docker build -t timemachine-cli-executor:latest .
cd ..

echo "Build completed successfully!"
echo ""
echo "Images built:"
echo "  - timemachine-api-server:latest"
echo "  - timemachine-cli-executor:latest"
echo ""
echo "Deploy with:"
echo "  kubectl apply -f k3s/"