#!/bin/bash
# Script to run API server locally

# Activate virtual environment
source ../../venv-test/bin/activate

# Load environment variables
export $(cat .env | grep -v '^#' | xargs)

# Run the API server
echo "Starting Time Machine Storage API Server..."
echo "Access the API at: http://localhost:8000"
echo "API documentation at: http://localhost:8000/docs"
echo ""

uvicorn app.main:app --reload --host 0.0.0.0 --port 8000