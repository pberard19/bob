#!/bin/bash

# Bob Uninstall Script
# Safely removes Bob and optionally frees up disk space

set +e  # Don't exit on error - we want to clean up as much as possible

echo "=========================================="
echo "Bob - Uninstall Script"
echo "=========================================="
echo ""

# Color codes
GREEN='\033[0;32m'
YELLOW='\033[1;33m'
RED='\033[0;31m'
NC='\033[0m' # No Color

print_info() {
    echo -e "${YELLOW}[INFO]${NC} $1"
}

print_warning() {
    echo -e "${RED}[WARNING]${NC} $1"
}

print_success() {
    echo -e "${GREEN}[✓]${NC} $1"
}

print_step() {
    echo -e "${GREEN}[STEP]${NC} $1"
}

# Calculate disk space that will be freed
calculate_space() {
    local total=0

    # Project data
    if [ -d "data" ]; then
        local data_size=$(du -sm data 2>/dev/null | awk '{print $1}')
        total=$((total + data_size))
    fi

    # Virtual environment
    if [ -d "venv" ]; then
        local venv_size=$(du -sm venv 2>/dev/null | awk '{print $1}')
        total=$((total + venv_size))
    fi

    echo $total
}

# Welcome message
echo "This script will help you remove Bob and free up disk space."
echo ""

PROJECT_SPACE=$(calculate_space)
echo "Current project size: ~${PROJECT_SPACE}MB"
echo ""

# Ask what to remove
echo "What would you like to remove?"
echo ""
echo "1. Project data only (keep Ollama and models) - Frees ~${PROJECT_SPACE}MB"
echo "2. Project + virtual environment - Frees ~${PROJECT_SPACE}MB"
echo "3. Everything including Ollama models - Frees ~15-20GB"
echo "4. Complete uninstall (Ollama, models, project) - Frees ~16GB+"
echo "5. Cancel"
echo ""

read -p "Enter choice [1-5]: " choice

case $choice in
    1)
        print_step "Removing project data only..."

        # Backup prompt
        if [ -d "data" ]; then
            echo ""
            read -p "Create backup before deleting? [y/N]: " backup
            if [[ $backup =~ ^[Yy]$ ]]; then
                if [ -f "src/backup.py" ]; then
                    print_info "Creating backup..."
                    source venv/bin/activate 2>/dev/null
                    python src/backup.py export 2>/dev/null || print_warning "Backup script not ready yet"
                else
                    print_warning "Backup script not implemented yet, skipping"
                fi
            fi

            echo ""
            print_warning "This will DELETE all campaign data (ChromaDB, SQLite, images)"
            read -p "Are you sure? [y/N]: " confirm

            if [[ $confirm =~ ^[Yy]$ ]]; then
                rm -rf data/chroma data/*.db data/images/* 2>/dev/null
                print_success "Project data removed"
                print_info "Backups preserved in data/backups/ (if any)"
            else
                print_info "Cancelled"
                exit 0
            fi
        else
            print_info "No data directory found"
        fi
        ;;

    2)
        print_step "Removing project and virtual environment..."

        # Backup prompt
        if [ -d "data" ]; then
            echo ""
            read -p "Create backup before deleting? [y/N]: " backup
            if [[ $backup =~ ^[Yy]$ ]]; then
                if [ -f "src/backup.py" ]; then
                    print_info "Creating backup..."
                    source venv/bin/activate 2>/dev/null
                    python src/backup.py export 2>/dev/null || print_warning "Backup script not ready yet"
                else
                    print_warning "Backup script not implemented yet, skipping"
                fi
            fi
        fi

        echo ""
        print_warning "This will DELETE:"
        echo "  - All campaign data"
        echo "  - Python virtual environment"
        echo "  - All generated files"
        read -p "Are you sure? [y/N]: " confirm

        if [[ $confirm =~ ^[Yy]$ ]]; then
            rm -rf data/chroma data/*.db data/images/* venv/ 2>/dev/null
            find . -type d -name __pycache__ -exec rm -r {} + 2>/dev/null
            print_success "Project data and virtual environment removed"
            print_info "Ollama and models preserved"
            print_info "Source code preserved"
            print_info "Backups preserved in data/backups/ (if any)"
        else
            print_info "Cancelled"
            exit 0
        fi
        ;;

    3)
        print_step "Removing Ollama models..."

        if ! command -v ollama &> /dev/null; then
            print_warning "Ollama not found, skipping"
        else
            echo ""
            print_info "Installed models:"
            ollama list

            echo ""
            print_warning "This will DELETE all Ollama models (~15GB)"
            print_info "Ollama itself will remain installed"
            read -p "Are you sure? [y/N]: " confirm

            if [[ $confirm =~ ^[Yy]$ ]]; then
                # Stop Ollama service
                print_info "Stopping Ollama service..."
                brew services stop ollama 2>/dev/null || true

                # Remove models
                print_info "Removing models..."
                ollama rm qwen2.5:14b 2>/dev/null || true
                ollama rm qwen2.5:7b 2>/dev/null || true
                ollama rm qwen2.5:32b 2>/dev/null || true
                ollama rm qwen2-vl:7b 2>/dev/null || true
                ollama rm mistral:7b-instruct 2>/dev/null || true
                ollama rm nomic-embed-text 2>/dev/null || true

                # Remove model directory
                rm -rf ~/.ollama/models/* 2>/dev/null

                print_success "All models removed"
                print_info "To reinstall: ollama pull qwen2.5:14b"
            else
                print_info "Cancelled"
                exit 0
            fi
        fi
        ;;

    4)
        print_step "Complete uninstall..."

        # Backup prompt
        if [ -d "data" ]; then
            echo ""
            read -p "Create backup before deleting? [y/N]: " backup
            if [[ $backup =~ ^[Yy]$ ]]; then
                if [ -f "src/backup.py" ]; then
                    print_info "Creating backup..."
                    source venv/bin/activate 2>/dev/null
                    python src/backup.py export 2>/dev/null || print_warning "Backup script not ready yet"
                else
                    print_warning "Backup script not implemented yet, skipping"
                fi
            fi
        fi

        echo ""
        print_warning "⚠️  COMPLETE UNINSTALL ⚠️"
        echo ""
        echo "This will DELETE:"
        echo "  - All campaign data (ChromaDB, SQLite, images)"
        echo "  - Python virtual environment"
        echo "  - Ollama installation"
        echo "  - All downloaded models (~15GB)"
        echo "  - All project files"
        echo ""
        echo "This will PRESERVE:"
        echo "  - Backups in data/backups/ (you can copy these elsewhere)"
        echo ""

        read -p "Type 'DELETE EVERYTHING' to confirm: " confirm

        if [[ $confirm == "DELETE EVERYTHING" ]]; then
            # Stop Ollama
            print_info "Stopping Ollama service..."
            brew services stop ollama 2>/dev/null || true

            # Remove Ollama models
            if command -v ollama &> /dev/null; then
                print_info "Removing Ollama models..."
                rm -rf ~/.ollama 2>/dev/null
            fi

            # Uninstall Ollama
            if command -v brew &> /dev/null; then
                print_info "Uninstalling Ollama..."
                brew uninstall ollama 2>/dev/null || true
            fi

            # Remove project files (except this script and backups)
            print_info "Removing project files..."
            rm -rf data/chroma data/*.db data/images/* venv/ 2>/dev/null
            find . -type d -name __pycache__ -exec rm -r {} + 2>/dev/null

            print_success "Complete uninstall finished"
            echo ""
            echo "Preserved files:"
            echo "  - data/backups/ (campaign backups)"
            echo "  - README.md, documentation"
            echo "  - install.sh (for reinstall)"
            echo "  - uninstall.sh (this script)"
            echo ""
            print_info "To reinstall: ./install.sh"
        else
            print_info "Cancelled - must type 'DELETE EVERYTHING' exactly"
            exit 0
        fi
        ;;

    5)
        print_info "Cancelled"
        exit 0
        ;;

    *)
        print_warning "Invalid choice"
        exit 1
        ;;
esac

echo ""
echo "=========================================="
echo -e "${GREEN}Uninstall Complete${NC}"
echo "=========================================="
echo ""

# Calculate freed space
NEW_PROJECT_SPACE=$(calculate_space)
FREED=$((PROJECT_SPACE - NEW_PROJECT_SPACE))

if [ $FREED -gt 0 ]; then
    echo "Freed approximately: ${FREED}MB"
fi

echo ""
echo "Next steps:"

case $choice in
    1)
        echo "  - Project structure intact"
        echo "  - Data cleared, ready for fresh start"
        echo "  - Run: ./run.sh (will create empty databases)"
        ;;
    2)
        echo "  - Reinstall environment: ./install.sh"
        echo "  - Or just reinstall packages: python3 -m venv venv && source venv/bin/activate && pip install -r requirements.txt"
        ;;
    3)
        echo "  - Reinstall models: ollama pull qwen2.5:14b"
        echo "  - Then: ./run.sh"
        ;;
    4)
        echo "  - To fully reinstall: ./install.sh"
        echo "  - Backups are in data/backups/ (if any)"
        ;;
esac

echo ""
