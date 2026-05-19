#!/bin/bash
# Thin pytest wrapper — activates the venv and forwards all arguments.
# Usage: ./scripts/test.sh [pytest args...]
# Examples:
#   ./scripts/test.sh tests/test_stt.py -v
#   ./scripts/test.sh tests/ -m "not slow" -q
#   ./scripts/test.sh tests/test_agent_setup.py -m slow -v

cd "$(dirname "$0")/.."

if [ -d "venv" ]; then
    source venv/bin/activate
fi

ulimit -n 4096
exec pytest "$@"
