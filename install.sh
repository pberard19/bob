#!/bin/bash

# Bob Installation Script

set -e

echo "=========================================="
echo "Bob - Local D&D Knowledge Agent"
echo "Installation Script"
echo "=========================================="
echo ""

GREEN='\033[0;32m'
YELLOW='\033[1;33m'
RED='\033[0;31m'
NC='\033[0m'

step()    { echo -e "${GREEN}[STEP]${NC} $1"; }
info()    { echo -e "${YELLOW}[INFO]${NC} $1"; }
success() { echo -e "${GREEN}[✓]${NC} $1"; }
fail()    { echo -e "${RED}[ERROR]${NC} $1"; exit 1; }

# ============================================================
# Step 1: System requirements
# ============================================================
step "Checking system requirements..."

[[ "$OSTYPE" == "darwin"* ]] || fail "macOS only. Detected: $OSTYPE"
success "Running on macOS"

ARCH=$(uname -m)
[[ "$ARCH" == "arm64" ]] && success "Apple Silicon detected" \
    || info "Intel Mac detected — performance will be slower"

TOTAL_RAM=$(sysctl -n hw.memsize)
RAM_GB=$((TOTAL_RAM / 1024 / 1024 / 1024))
info "RAM: ${RAM_GB}GB"
[ $RAM_GB -lt 16 ] && fail "Minimum 16GB RAM required."
[ $RAM_GB -lt 32 ] && info "16–24GB RAM — smaller models recommended." \
    || success "32GB+ RAM — optimal"

FREE_SPACE=$(df -g . | awk 'NR==2 {print $4}')
[ $FREE_SPACE -lt 20 ] && fail "Need ~20GB free disk space, have ${FREE_SPACE}GB"
success "Sufficient disk space"

echo ""

# ============================================================
# Step 2: Homebrew
# ============================================================
step "Checking Homebrew..."

if ! command -v brew &> /dev/null; then
    info "Installing Homebrew..."
    /bin/bash -c "$(curl -fsSL https://raw.githubusercontent.com/Homebrew/install/HEAD/install.sh)"
    [[ "$ARCH" == "arm64" ]] && {
        echo 'eval "$(/opt/homebrew/bin/brew shellenv)"' >> ~/.zprofile
        eval "$(/opt/homebrew/bin/brew shellenv)"
    }
    success "Homebrew installed"
else
    success "Homebrew already installed"
fi

echo ""

# ============================================================
# Step 3: System dependencies
# ============================================================
step "Installing system dependencies..."

# Ollama (local LLM server)
if ! command -v ollama &> /dev/null; then
    info "Installing Ollama..."
    brew install ollama
    success "Ollama installed"
else
    success "Ollama already installed"
fi

# PortAudio (required by sounddevice for microphone/speaker I/O)
if ! brew list portaudio &> /dev/null 2>&1; then
    info "Installing portaudio (required for voice I/O)..."
    brew install portaudio
    success "portaudio installed"
else
    success "portaudio already installed"
fi

echo ""

# ============================================================
# Step 4: Start Ollama and download LLM models
# ============================================================
step "Starting Ollama..."

brew services start ollama || true
sleep 3

if ! curl -s http://localhost:11434/api/tags > /dev/null 2>&1; then
    info "Starting Ollama in background..."
    ollama serve > /dev/null 2>&1 &
    sleep 5
fi

curl -s http://localhost:11434/api/tags > /dev/null 2>&1 \
    && success "Ollama is running" \
    || fail "Ollama failed to start"

step "Downloading LLM models..."

model_exists() { ollama list 2>/dev/null | grep -q "$1"; }

if model_exists "llama3.1:8b"; then
    success "llama3.1:8b already downloaded"
else
    info "Downloading llama3.1:8b (~4.7GB)..."
    ollama pull llama3.1:8b
    success "llama3.1:8b downloaded"
fi

if model_exists "nomic-embed-text"; then
    success "nomic-embed-text already downloaded"
else
    info "Downloading nomic-embed-text (~280MB)..."
    ollama pull nomic-embed-text
    success "nomic-embed-text downloaded"
fi

echo ""

# ============================================================
# Step 5: Python virtual environment
# ============================================================
step "Setting up Python environment..."

if [ ! -d "venv" ]; then
    info "Creating virtual environment..."
    if command -v python3.13 &> /dev/null; then
        python3.13 -m venv venv
        success "Virtual environment created (Python 3.13)"
    else
        python3 -m venv venv
        success "Virtual environment created"
    fi
else
    success "Virtual environment already exists"
fi

source venv/bin/activate
pip install --upgrade pip -q

step "Installing Python packages..."
pip install -r requirements.txt
success "Python packages installed"

echo ""

# ============================================================
# Step 6: Download TTS voice model
# ============================================================
step "Downloading TTS voice model (en_GB northern_english_male)..."

VOICE_ID="en_GB-northern_english_male-medium"
VOICE_DIR="data/voices"
HF_BASE="https://huggingface.co/rhasspy/piper-voices/resolve/main/en/en_GB/northern_english_male/medium"

mkdir -p "$VOICE_DIR"

download_if_missing() {
    local path="$VOICE_DIR/$1"
    local url="$HF_BASE/$1"
    if [ ! -f "$path" ] || [ ! -s "$path" ]; then
        info "Downloading $1..."
        curl -L --progress-bar -o "$path" "$url"
        success "Downloaded $1"
    else
        success "$1 already present"
    fi
}

download_if_missing "${VOICE_ID}.onnx"
download_if_missing "${VOICE_ID}.onnx.json"

# Validate the JSON config is parseable
python3 -c "import json; json.load(open('$VOICE_DIR/${VOICE_ID}.onnx.json'))" 2>/dev/null \
    && success "Voice model config validated" \
    || { info "Voice config invalid — re-downloading..."; \
         rm -f "$VOICE_DIR/${VOICE_ID}.onnx.json"; \
         curl -L --progress-bar -o "$VOICE_DIR/${VOICE_ID}.onnx.json" "$HF_BASE/${VOICE_ID}.onnx.json"; \
         success "Voice config re-downloaded"; }

echo ""

# ============================================================
# Step 7: Create data directories
# ============================================================
step "Creating data directories..."

mkdir -p data/chroma data/images data/backups data/voices
success "Data directories ready"

echo ""
echo "=========================================="
echo -e "${GREEN}Installation Complete!${NC}"
echo "=========================================="
echo ""
echo "Models installed:"
echo "  - llama3.1:8b        (intent classification)"
echo "  - nomic-embed-text   (semantic search)"
echo "  - ${VOICE_ID}  (TTS voice)"
echo ""
echo "Next steps:"
echo "  1. Verify install:  ./scripts/verify.sh"
echo "  2. Start Bob:       ./run.sh"
echo "  3. Open browser:    http://localhost:7860"
echo ""
