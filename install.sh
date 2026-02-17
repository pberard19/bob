#!/bin/bash

# Bob Installation Script
# Installs all dependencies for local D&D knowledge agent

set -e  # Exit on error

echo "=========================================="
echo "Bob - Local D&D Knowledge Agent"
echo "Installation Script"
echo "=========================================="
echo ""

# Color codes for output
GREEN='\033[0;32m'
YELLOW='\033[1;33m'
RED='\033[0;31m'
NC='\033[0m' # No Color

# Helper functions
print_step() {
    echo -e "${GREEN}[STEP]${NC} $1"
}

print_info() {
    echo -e "${YELLOW}[INFO]${NC} $1"
}

print_error() {
    echo -e "${RED}[ERROR]${NC} $1"
}

print_success() {
    echo -e "${GREEN}[✓]${NC} $1"
}

# Step 1: Check system requirements
print_step "Checking system requirements..."

# Check if running on macOS
if [[ "$OSTYPE" != "darwin"* ]]; then
    print_error "This script is designed for macOS. Detected: $OSTYPE"
    exit 1
fi
print_success "Running on macOS"

# Check for Apple Silicon
ARCH=$(uname -m)
if [[ "$ARCH" != "arm64" ]]; then
    print_info "Warning: Not running on Apple Silicon (detected: $ARCH)"
    print_info "Performance may be slower on Intel Macs"
else
    print_success "Apple Silicon detected"
fi

# Check RAM (require at least 16GB, recommend 32GB)
TOTAL_RAM=$(sysctl -n hw.memsize)
RAM_GB=$((TOTAL_RAM / 1024 / 1024 / 1024))
print_info "Detected RAM: ${RAM_GB}GB"

if [ $RAM_GB -lt 16 ]; then
    print_error "Insufficient RAM. Minimum 16GB required, 32GB recommended."
    exit 1
elif [ $RAM_GB -lt 32 ]; then
    print_info "Warning: 16-24GB RAM detected. Consider using smaller models."
else
    print_success "32GB+ RAM detected - optimal configuration"
fi

# Check disk space (need ~20GB free)
FREE_SPACE=$(df -g . | awk 'NR==2 {print $4}')
if [ $FREE_SPACE -lt 20 ]; then
    print_error "Insufficient disk space. Need ~20GB free, have ${FREE_SPACE}GB"
    exit 1
fi
print_success "Sufficient disk space available"

echo ""

# Step 2: Install Homebrew if needed
print_step "Checking Homebrew installation..."

if ! command -v brew &> /dev/null; then
    print_info "Homebrew not found. Installing..."
    /bin/bash -c "$(curl -fsSL https://raw.githubusercontent.com/Homebrew/install/HEAD/install.sh)"

    # Add Homebrew to PATH for Apple Silicon
    if [[ "$ARCH" == "arm64" ]]; then
        echo 'eval "$(/opt/homebrew/bin/brew shellenv)"' >> ~/.zprofile
        eval "$(/opt/homebrew/bin/brew shellenv)"
    fi
    print_success "Homebrew installed"
else
    print_success "Homebrew already installed"
fi

echo ""

# Step 3: Install Ollama
print_step "Installing Ollama..."

if ! command -v ollama &> /dev/null; then
    print_info "Installing Ollama via Homebrew..."
    brew install ollama
    print_success "Ollama installed"
else
    print_success "Ollama already installed"
fi

# Start Ollama service
print_info "Starting Ollama service..."
brew services start ollama || true
sleep 3  # Give Ollama time to start

# Verify Ollama is running
if curl -s http://localhost:11434/api/tags > /dev/null 2>&1; then
    print_success "Ollama service is running"
else
    print_info "Starting Ollama in background..."
    ollama serve > /dev/null 2>&1 &
    sleep 5
fi

echo ""

# Step 4: Download LLM models
print_step "Downloading LLM models (this may take 15-30 minutes)..."

# Function to check if model exists
model_exists() {
    ollama list | grep -q "$1"
}

# Download main reasoning model
MODEL_MAIN="qwen2.5:14b"
if [ $RAM_GB -lt 24 ]; then
    MODEL_MAIN="qwen2.5:7b"
    print_info "Using 7B model due to RAM constraints"
fi

if model_exists "$MODEL_MAIN"; then
    print_success "$MODEL_MAIN already downloaded"
else
    print_info "Downloading $MODEL_MAIN (~8-10GB)..."
    ollama pull $MODEL_MAIN
    print_success "$MODEL_MAIN downloaded"
fi

# Download vision model
if model_exists "llava:7b"; then
    print_success "llava:7b already downloaded"
else
    print_info "Downloading llava:7b (~5GB)..."
    ollama pull llava:7b
    print_success "llava:7b downloaded"
fi

# Download embedding model
if model_exists "nomic-embed-text"; then
    print_success "nomic-embed-text already downloaded"
else
    print_info "Downloading nomic-embed-text (~1GB)..."
    ollama pull nomic-embed-text
    print_success "nomic-embed-text downloaded"
fi

echo ""

# Step 5: Set up Python virtual environment
print_step "Setting up Python environment..."

# Check Python version
PYTHON_VERSION=$(python3 --version 2>&1 | awk '{print $2}')
print_info "Python version: $PYTHON_VERSION"

# Create virtual environment if it doesn't exist
if [ ! -d "venv" ]; then
    print_info "Creating Python virtual environment..."
    # Try Python 3.13 first (compatible with all packages)
    if command -v python3.13 &> /dev/null; then
        python3.13 -m venv venv
        print_success "Virtual environment created (Python 3.13)"
    # elif command -v python3.12 &> /dev/null; then
    #     python3.12 -m venv venv
    #     print_success "Virtual environment created (Python 3.12)"
    # elif command -v python3.11 &> /dev/null; then
    #     python3.11 -m venv venv
    #     print_success "Virtual environment created (Python 3.11)"
    # else
    #     print_warning "Python 3.13/3.12/3.11 not found, using default python3"
    #     python3 -m venv venv
    #     print_success "Virtual environment created"
    fi
else
    print_success "Virtual environment already exists"
fi

# Activate virtual environment
source venv/bin/activate

# Upgrade pip
print_info "Upgrading pip..."
pip install --upgrade pip > /dev/null 2>&1

echo ""

# Step 6: Install Python dependencies
print_step "Installing Python packages..."

if [ ! -f "requirements.txt" ]; then
    print_info "Creating requirements.txt..."
    cat > requirements.txt << EOF
gradio==4.44.0
langchain==0.3.7
langchain-community==0.3.5
langgraph==0.2.45
chromadb==0.5.23
sentence-transformers==3.3.1
pillow==11.0.0
sqlalchemy==2.0.36
pypdf==5.1.0
requests==2.32.3
pydantic==2.10.3
EOF
    print_success "requirements.txt created"
fi

print_info "Installing packages (this may take 5-10 minutes)..."
pip install -r requirements.txt

print_success "All Python packages installed"

echo ""

# Step 7: Create project structure
print_step "Creating project structure..."

# Create directories
mkdir -p data/chroma
mkdir -p data/images
mkdir -p data/backups
mkdir -p src
mkdir -p tests

print_success "Directories created"

# Create .gitignore
if [ ! -f ".gitignore" ]; then
    cat > .gitignore << EOF
# Virtual environment
venv/
__pycache__/
*.pyc

# Data directories (local only)
data/chroma/
data/images/
data/*.db
data/*.db-journal

# Backups are safe to commit (optional)
# data/backups/

# IDE
.vscode/
.idea/
*.swp
*.swo

# OS
.DS_Store
Thumbs.db

# Logs
*.log
EOF
    print_success ".gitignore created"
fi

echo ""

# Step 8: Create placeholder files
print_step "Creating placeholder source files..."

# Create empty source files if they don't exist
touch src/__init__.py
touch src/config.py
touch src/storage.py
touch src/tools.py
touch src/agent.py
touch src/ui.py

touch tests/__init__.py
touch tests/test_storage.py

print_success "Placeholder files created"

echo ""

# Step 9: Initialize databases
print_step "Initializing databases..."

print_info "ChromaDB will be initialized on first run"
print_info "SQLite database will be created on first run"

print_success "Database setup complete"

echo ""

# Step 10: Create run script
if [ ! -f "run.sh" ]; then
    print_info "Creating run.sh launcher..."
    cat > run.sh << 'EOF'
#!/bin/bash

echo "Starting Bob - D&D Knowledge Agent..."

# Start Ollama if not running
if ! curl -s http://localhost:11434/api/tags > /dev/null 2>&1; then
    echo "Starting Ollama service..."
    brew services start ollama || ollama serve > /dev/null 2>&1 &
    sleep 3
fi

# Activate virtual environment
source venv/bin/activate

# Run the application
python src/ui.py
EOF
    chmod +x run.sh
    print_success "run.sh created"
fi

echo ""
echo "=========================================="
echo -e "${GREEN}Installation Complete!${NC}"
echo "=========================================="
echo ""
echo "Next steps:"
echo "  1. Run verification: ./verify.sh"
echo "  2. Start Bob: ./run.sh"
echo "  3. Open browser: http://localhost:7860"
echo ""
echo "Models installed:"
echo "  - $MODEL_MAIN (main reasoning)"
echo "  - llava:7b (vision)"
echo "  - nomic-embed-text (embeddings)"
echo ""
echo "Total installation size: ~15-20GB"
echo ""
