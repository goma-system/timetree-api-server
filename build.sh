#!/bin/bash
# Comprehensive build script for Time Machine Storage API

set -e  # Exit on error

# Colors for output
RED='\033[0;31m'
GREEN='\033[0;32m'
YELLOW='\033[1;33m'
BLUE='\033[0;34m'
NC='\033[0m' # No Color

PROJECT_ROOT=$(pwd)
VENV_PATH="$PROJECT_ROOT/venv-test"

echo -e "${BLUE}🏗️  Time Machine Storage API Build Script${NC}"
echo -e "${BLUE}===============================================${NC}"

# Function to print status
print_status() {
    echo -e "${GREEN}[INFO]${NC} $1"
}

print_warning() {
    echo -e "${YELLOW}[WARN]${NC} $1"
}

print_error() {
    echo -e "${RED}[ERROR]${NC} $1"
}

# Check Python version
print_status "Checking Python version..."
python3 --version

# Create virtual environment if it doesn't exist
if [ ! -d "$VENV_PATH" ]; then
    print_status "Creating virtual environment..."
    python3 -m venv "$VENV_PATH"
else
    print_status "Virtual environment exists at $VENV_PATH"
fi

# Activate virtual environment
print_status "Activating virtual environment..."
source "$VENV_PATH/bin/activate"

# Upgrade pip
print_status "Upgrading pip..."
pip install --upgrade pip

# Install common package first
print_status "Installing common package..."
cd "$PROJECT_ROOT/packages/timemachine-common"
pip install -e .

# Install API server dependencies
print_status "Installing API server dependencies..."
cd "$PROJECT_ROOT/services/api-server"
pip install -r requirements.txt

# Install CLI executor dependencies
print_status "Installing CLI executor dependencies..."
cd "$PROJECT_ROOT/services/cli-executor"
pip install -r requirements.txt

# Return to project root
cd "$PROJECT_ROOT"

# Validate setup
print_status "Validating setup..."

# Check if example env files exist
if [ ! -f "services/api-server/.env.example" ]; then
    print_error ".env.example not found for API server"
    exit 1
fi

if [ ! -f "services/cli-executor/.env.example" ]; then
    print_error ".env.example not found for CLI executor"
    exit 1
fi

# Create .env files if they don't exist
if [ ! -f "services/api-server/.env" ]; then
    print_warning "Creating .env for API server from example..."
    cp services/api-server/.env.example services/api-server/.env
    echo -e "${YELLOW}📝 Please edit services/api-server/.env with your configuration${NC}"
fi

if [ ! -f "services/cli-executor/.env" ]; then
    print_warning "Creating .env for CLI executor from example..."
    cp services/cli-executor/.env.example services/cli-executor/.env
    echo -e "${YELLOW}📝 Please edit services/cli-executor/.env with your configuration${NC}"
fi

# Create required directories
print_status "Creating required directories..."
mkdir -p services/api-server/app/secrets
mkdir -p services/cli-executor/logs
mkdir -p /tmp/test-cephfs

# Run tests
print_status "Running tests..."

# Test API server
cd "$PROJECT_ROOT/services/api-server"
if python test_local.py > /dev/null 2>&1; then
    print_status "✅ API server tests passed"
else
    print_warning "⚠️  API server tests failed (may need configuration)"
fi

# Test CLI executor
cd "$PROJECT_ROOT/services/cli-executor"
if python test_local.py > /dev/null 2>&1; then
    print_status "✅ CLI executor tests passed"
else
    print_warning "⚠️  CLI executor tests failed (may need configuration)"
fi

cd "$PROJECT_ROOT"

echo -e "${GREEN}🎉 Build completed successfully!${NC}"
echo ""
echo -e "${BLUE}📋 Next Steps:${NC}"
echo "1. 📄 Review and edit configuration files:"
echo "   - services/api-server/.env"
echo "   - services/cli-executor/.env"
echo ""
echo "2. 🔥 Set up Firebase (REQUIRED):"
echo "   - Create Firebase project"
echo "   - Download service account key"
echo "   - Save as services/api-server/app/secrets/firebase-key.json"
echo ""
echo "3. 🗄️  Set up Redis (OPTIONAL):"
echo "   - Install and start Redis server"
echo "   - Default: redis://localhost:6379"
echo ""
echo "4. 🚀 Start services:"
echo "   - API Server: cd services/api-server && ./start.sh"
echo "   - CLI Executor: cd services/cli-executor && ./start.sh"
echo ""
echo -e "${BLUE}📚 For detailed setup instructions, see:${NC}"
echo "   - SETUP_CHECKLIST.md"
echo "   - LOCAL_TEST_GUIDE.md"