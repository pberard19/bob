#!/bin/bash

# Bob Verification Script
# Checks that all dependencies are properly installed

# Always run from project root
cd "$(dirname "$0")/.."

set +e  # Don't exit on error - we want to check everything

echo "=========================================="
echo "Bob - Installation Verification"
echo "=========================================="
echo ""

# Color codes
GREEN='\033[0;32m'
RED='\033[0;31m'
YELLOW='\033[1;33m'
NC='\033[0m'

PASS=0
FAIL=0

check_pass() {
    echo -e "${GREEN}[✓]${NC} $1"
    ((PASS++))
}

check_fail() {
    echo -e "${RED}[✗]${NC} $1"
    ((FAIL++))
}

check_warn() {
    echo -e "${YELLOW}[!]${NC} $1"
}

# System checks
echo "System Requirements:"
echo "--------------------"

# Check macOS
if [[ "$OSTYPE" == "darwin"* ]]; then
    check_pass "Running on macOS"
else
    check_fail "Not running on macOS (detected: $OSTYPE)"
fi

# Check architecture
ARCH=$(uname -m)
if [[ "$ARCH" == "arm64" ]]; then
    check_pass "Apple Silicon detected"
elif [[ "$ARCH" == "x86_64" ]]; then
    check_warn "Intel Mac detected (slower performance expected)"
else
    check_fail "Unknown architecture: $ARCH"
fi

# Check RAM
TOTAL_RAM=$(sysctl -n hw.memsize)
RAM_GB=$((TOTAL_RAM / 1024 / 1024 / 1024))
if [ $RAM_GB -ge 32 ]; then
    check_pass "RAM: ${RAM_GB}GB (optimal)"
elif [ $RAM_GB -ge 16 ]; then
    check_warn "RAM: ${RAM_GB}GB (minimum met, 32GB recommended)"
else
    check_fail "RAM: ${RAM_GB}GB (need at least 16GB)"
fi

# Check disk space
FREE_SPACE=$(df -g . | awk 'NR==2 {print $4}')
if [ $FREE_SPACE -ge 20 ]; then
    check_pass "Disk space: ${FREE_SPACE}GB free"
else
    check_warn "Disk space: ${FREE_SPACE}GB free (need ~20GB)"
fi

echo ""
echo "Software Dependencies:"
echo "----------------------"

# Check Homebrew
if command -v brew &> /dev/null; then
    check_pass "Homebrew installed ($(brew --version | head -n1))"
else
    check_fail "Homebrew not found"
fi

# Check Ollama
if command -v ollama &> /dev/null; then
    check_pass "Ollama installed ($(ollama --version))"
else
    check_fail "Ollama not found"
fi

# Check if Ollama is running
if curl -s http://localhost:11434/api/tags > /dev/null 2>&1; then
    check_pass "Ollama service is running"
else
    check_fail "Ollama service not running (try: brew services start ollama)"
fi

# Check Python
if command -v python3 &> /dev/null; then
    PY_VERSION=$(python3 --version 2>&1 | awk '{print $2}')
    check_pass "Python installed (version $PY_VERSION)"
else
    check_fail "Python3 not found"
fi

echo ""
echo "LLM Models:"
echo "-----------"

# Check installed models
if command -v ollama &> /dev/null; then
    # Check qwen2.5
    if ollama list 2>/dev/null | grep -q "qwen2.5"; then
        MODEL_SIZE=$(ollama list 2>/dev/null | grep "qwen2.5" | head -n1 | awk '{print $1}')
        check_pass "Main model installed: $MODEL_SIZE"
    else
        check_fail "Main model not found (qwen2.5:14b or qwen2.5:7b)"
    fi

    # Check vision model
    if ollama list 2>/dev/null | grep -q "llava:7b"; then
        check_pass "Vision model installed: llava:7b"
    else
        check_fail "Vision model not found (llava:7b)"
    fi

    # Check embedding model
    if ollama list 2>/dev/null | grep -q "nomic-embed-text"; then
        check_pass "Embedding model installed: nomic-embed-text"
    else
        check_fail "Embedding model not found (nomic-embed-text)"
    fi
else
    check_fail "Cannot check models - Ollama not installed"
fi

echo ""
echo "Python Environment:"
echo "-------------------"

# Check virtual environment
if [ -d "venv" ]; then
    check_pass "Virtual environment exists"

    # Activate and check packages
    source venv/bin/activate 2>/dev/null

    # Check key packages
    declare -a packages=("gradio" "langchain" "langgraph" "chromadb" "sentence_transformers")

    for pkg in "${packages[@]}"; do
        if python -c "import $pkg" 2>/dev/null; then
            VERSION=$(python -c "import $pkg; print($pkg.__version__)" 2>/dev/null || echo "unknown")
            check_pass "$pkg installed (v$VERSION)"
        else
            check_fail "$pkg not installed"
        fi
    done
else
    check_fail "Virtual environment not found"
fi

echo ""
echo "Project Structure:"
echo "------------------"

# Check directories
declare -a dirs=("data" "data/chroma" "data/images" "data/backups" "src" "tests")

for dir in "${dirs[@]}"; do
    if [ -d "$dir" ]; then
        check_pass "Directory exists: $dir/"
    else
        check_fail "Directory missing: $dir/"
    fi
done

# Check key files
declare -a files=("README.md" "install.sh" "verify.sh" "requirements.txt" "src/config.py" "src/storage.py" "src/tools.py" "src/agent.py" "src/ui.py")

for file in "${files[@]}"; do
    if [ -f "$file" ]; then
        check_pass "File exists: $file"
    else
        check_fail "File missing: $file"
    fi
done

echo ""
echo "Quick Functionality Tests:"
echo "--------------------------"

# Test Ollama API
if curl -s http://localhost:11434/api/tags > /dev/null 2>&1; then
    check_pass "Ollama API responding"
else
    check_fail "Ollama API not responding"
fi

# Test Python imports (if venv exists)
if [ -d "venv" ]; then
    source venv/bin/activate 2>/dev/null

    if python -c "import chromadb; chromadb.Client()" 2>/dev/null; then
        check_pass "ChromaDB can initialize"
    else
        check_warn "ChromaDB initialization test skipped or failed"
    fi
fi

echo ""
echo "=========================================="
echo "Verification Summary"
echo "=========================================="
echo -e "${GREEN}Passed:${NC} $PASS checks"
echo -e "${RED}Failed:${NC} $FAIL checks"
echo ""

if [ $FAIL -eq 0 ]; then
    echo -e "${GREEN}✓ All checks passed!${NC}"
    echo ""
    echo "You're ready to run Bob:"
    echo "  ./run.sh"
    echo ""
    echo "Then open: http://localhost:7860"
    exit 0
else
    echo -e "${RED}✗ Some checks failed${NC}"
    echo ""
    echo "To fix issues:"
    echo "  1. Review failed checks above"
    echo "  2. Re-run: ./install.sh"
    echo "  3. Check README.md troubleshooting section"
    exit 1
fi
