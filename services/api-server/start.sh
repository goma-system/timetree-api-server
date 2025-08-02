#!/bin/bash
# Production-ready startup script for API Server

set -e  # Exit on error

# Colors for output
RED='\033[0;31m'
GREEN='\033[0;32m'
YELLOW='\033[1;33m'
NC='\033[0m' # No Color

echo -e "${GREEN}🚀 Starting Time Machine Storage API Server${NC}"

# Check if virtual environment exists
if [ ! -d "../../venv-test" ]; then
    echo -e "${RED}❌ Virtual environment not found at ../../venv-test${NC}"
    echo "Please run: python3 -m venv ../../venv-test && source ../../venv-test/bin/activate && pip install -r requirements.txt"
    exit 1
fi

# Activate virtual environment
source ../../venv-test/bin/activate

# Check if .env file exists
if [ ! -f ".env" ]; then
    echo -e "${YELLOW}⚠️  .env file not found. Creating from example...${NC}"
    if [ -f ".env.example" ]; then
        cp .env.example .env
        echo -e "${YELLOW}📝 Please edit .env file with your configuration${NC}"
    else
        echo -e "${RED}❌ .env.example not found${NC}"
        exit 1
    fi
fi

# Load environment variables
export $(cat .env | grep -v '^#' | xargs)

# Check Firebase credentials
if [ ! -f "$TM_FIREBASE_CREDENTIALS_PATH" ]; then
    echo -e "${YELLOW}⚠️  Firebase credentials not found at: $TM_FIREBASE_CREDENTIALS_PATH${NC}"
    echo "This will disable authentication features."
fi

# Check Redis connection (optional)
if command -v redis-cli &> /dev/null; then
    if redis-cli ping &> /dev/null; then
        echo -e "${GREEN}✅ Redis connection OK${NC}"
    else
        echo -e "${YELLOW}⚠️  Redis not available - some features will be disabled${NC}"
    fi
else
    echo -e "${YELLOW}⚠️  Redis CLI not found - cannot test Redis connection${NC}"
fi

# Run tests first
echo -e "${GREEN}🧪 Running pre-start tests...${NC}"
if python test_local.py; then
    echo -e "${GREEN}✅ All tests passed${NC}"
else
    echo -e "${RED}❌ Tests failed. Please check configuration.${NC}"
    exit 1
fi

# Start the server
echo -e "${GREEN}🌟 Starting API server...${NC}"
echo -e "${GREEN}📡 API available at: http://localhost:${TM_PORT:-8000}${NC}"
echo -e "${GREEN}📚 Documentation at: http://localhost:${TM_PORT:-8000}/docs${NC}"
echo -e "${GREEN}💚 Health check at: http://localhost:${TM_PORT:-8000}/health${NC}"
echo ""

# Add graceful shutdown handling
trap 'echo -e "\n${YELLOW}🛑 Shutting down server...${NC}"; exit 0' INT TERM

uvicorn app.main:app --host ${TM_HOST:-0.0.0.0} --port ${TM_PORT:-8000} --reload