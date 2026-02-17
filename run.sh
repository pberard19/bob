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
