#!/bin/bash

# Master Test Runner
# Runs all tests for Bob - D&D Knowledge Agent

# Always run from project root regardless of where the script is called from
cd "$(dirname "$0")/.."

echo "=========================================="
echo "Bob - Master Test Suite"
echo "Running all tests across all phases"
echo "=========================================="
echo ""

# Activate virtual environment if it exists
if [ -d "venv" ]; then
    source venv/bin/activate
else
    echo "Warning: Virtual environment not found. Using system Python."
fi

# Check if Ollama is running
echo "Checking prerequisites..."
if curl -s http://localhost:11434/api/tags > /dev/null 2>&1; then
    echo "✓ Ollama is running"
else
    echo "✗ Ollama is not running"
    echo ""
    echo "Please start Ollama before running tests:"
    echo "  brew services start ollama"
    echo ""
    exit 1
fi

# Check if main model is available
if ollama list 2>/dev/null | grep -q "qwen2.5:14b"; then
    echo "✓ Main model (qwen2.5:14b) is available"
else
    echo "⚠ Main model not found (some tests may fail)"
fi

# Check if embedding model is available
if ollama list 2>/dev/null | grep -q "nomic-embed-text"; then
    echo "✓ Embedding model (nomic-embed-text) is available"
else
    echo "✗ Embedding model not found"
    echo ""
    echo "Please download the embedding model:"
    echo "  ollama pull nomic-embed-text"
    echo ""
    exit 1
fi

echo ""
echo "=========================================="
echo "Cleaning up old test directories..."
echo "=========================================="
echo ""

# Clean up any leftover test directories from previous runs
TEMP_DIR=$(python3 -c "import tempfile; print(tempfile.gettempdir())")
echo "Temp directory: $TEMP_DIR"

# Count and remove old test directories
OLD_TEST_DIRS=$(find "$TEMP_DIR" -maxdepth 1 -name "bob_test_*" -type d 2>/dev/null | wc -l | tr -d ' ')
if [ "$OLD_TEST_DIRS" -gt 0 ]; then
    echo "Found $OLD_TEST_DIRS old test directories"
    echo "Removing..."
    find "$TEMP_DIR" -maxdepth 1 -name "bob_test_*" -type d -exec rm -rf {} + 2>/dev/null
    echo "✓ Cleanup complete"
else
    echo "✓ No old test directories found"
fi

echo ""
echo "=========================================="
echo "Running fast tests (no Ollama required)..."
echo "=========================================="
echo ""

# Fast tests: skip anything marked 'slow' (requires real LLM inference)
pytest tests/ -v --tb=short -m "not slow"

FAST_EXIT=$?

echo ""
echo "=========================================="
echo "Running slow tests (requires Ollama)..."
echo "=========================================="
echo ""

pytest tests/ -v --tb=short -m "slow"

SLOW_EXIT=$?

# Overall exit: fail if either suite failed
if [ $FAST_EXIT -ne 0 ] || [ $SLOW_EXIT -ne 0 ]; then
    EXIT_CODE=1
else
    EXIT_CODE=0
fi

echo ""
echo "=========================================="
echo "Post-test cleanup..."
echo "=========================================="
echo ""

# Clean up test directories after test run
sleep 1  # Give time for any lingering processes
NEW_TEST_DIRS=$(find "$TEMP_DIR" -maxdepth 1 -name "bob_test_*" -type d 2>/dev/null | wc -l | tr -d ' ')
if [ "$NEW_TEST_DIRS" -gt 0 ]; then
    echo "Cleaning up $NEW_TEST_DIRS test directories..."
    find "$TEMP_DIR" -maxdepth 1 -name "bob_test_*" -type d -exec rm -rf {} + 2>/dev/null
    echo "✓ Cleanup complete"
else
    echo "✓ No test directories to clean"
fi

echo ""
echo "=========================================="
if [ $EXIT_CODE -eq 0 ]; then
    echo "✓✓✓ ALL TESTS PASSED ✓✓✓"
    echo "=========================================="
    echo ""
    echo "Test Summary:"
    echo "  Phase 1: Storage Layer (6 test files)"
    echo "    ✓ Configuration"
    echo "    ✓ Database Initialization"
    echo "    ✓ Entity Storage (Write)"
    echo "    ✓ Entity Retrieval (Read)"
    echo "    ✓ Relationships"
    echo "    ✓ Backup & Export"
    echo ""
    echo "  Phase 2: Tools Layer (4 test files)"
    echo "    ✓ Store Knowledge Tool"
    echo "    ✓ Search Knowledge Tool"
    echo "    ✓ Query Structured Tool"
    echo "    ✓ Generate Wiki Tool"
    echo ""
    echo "  Phase 3: Agent Layer (1 test file)"
    echo "    ✓ Agent Setup"
    echo ""
    echo "Bob is fully operational! 🎉"
else
    echo "✗✗✗ SOME TESTS FAILED ✗✗✗"
    echo "=========================================="
    echo ""
    echo "Please review the errors above and fix before proceeding."
    echo ""
    echo "Common issues:"
    echo "  • Ollama not running: brew services start ollama"
    echo "  • Model not available: ollama pull <model-name>"
    echo "  • Port conflicts: Check if port 11434 is available"
    echo "  • Database issues: Run ./diagnose_db.py"
    echo ""
    echo "To diagnose database issues:"
    echo "  python diagnose_db.py"
fi

exit $EXIT_CODE
