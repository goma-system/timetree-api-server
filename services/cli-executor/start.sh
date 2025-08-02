#!/bin/bash
# Production-ready startup script for CLI Executor

set -e  # Exit on error

# Colors for output
RED='\033[0;31m'
GREEN='\033[0;32m'
YELLOW='\033[1;33m'
NC='\033[0m' # No Color

echo -e "${GREEN}🔧 Starting Time Machine CLI Executor${NC}"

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

# Validate required environment variables
if [ -z "$CE_NODE_ID" ]; then
    echo -e "${RED}❌ CE_NODE_ID environment variable is required${NC}"
    exit 1
fi

if [ -z "$CE_CEPHFS_PATH" ]; then
    echo -e "${RED}❌ CE_CEPHFS_PATH environment variable is required${NC}"
    exit 1
fi

# Check CephFS path
if [ ! -d "$CE_CEPHFS_PATH" ]; then
    echo -e "${YELLOW}⚠️  CephFS path not found: $CE_CEPHFS_PATH${NC}"
    echo -e "${YELLOW}Creating test directory for development...${NC}"
    mkdir -p "$CE_CEPHFS_PATH"
fi

# Check permissions
if [ ! -w "$CE_CEPHFS_PATH" ]; then
    echo -e "${YELLOW}⚠️  CephFS path is not writable: $CE_CEPHFS_PATH${NC}"
    echo "Storage operations may fail."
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
echo -e "${GREEN}🌟 Starting CLI Executor...${NC}"
echo -e "${GREEN}🔧 Node ID: $CE_NODE_ID${NC}"
echo -e "${GREEN}📁 CephFS Path: $CE_CEPHFS_PATH${NC}"
echo -e "${GREEN}📡 API available at: http://localhost:${CE_PORT:-8001}${NC}"
echo -e "${GREEN}💚 Health check at: http://localhost:${CE_PORT:-8001}/health${NC}"
echo ""

# Add graceful shutdown handling
trap 'echo -e "\n${YELLOW}🛑 Shutting down CLI executor...${NC}"; exit 0' INT TERM

uvicorn main:app --host ${CE_HOST:-0.0.0.0} --port ${CE_PORT:-8001} --reload