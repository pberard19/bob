# Bob - Quick Reference

## Installation

```bash
# One-time setup
chmod +x install.sh
./install.sh

# Verify installation
chmod +x verify.sh
./verify.sh
```

## Daily Usage

```bash
# Start Bob
./run.sh

# Stop Bob
# Press Ctrl+C in terminal
```

## Common Commands

### Check System Status
```bash
# Is Ollama running?
curl http://localhost:11434/api/tags

# List installed models
ollama list

# Check available RAM
sysctl -n hw.memsize | awk '{print $1/1024/1024/1024 " GB"}'
```

### Manage Ollama Service
```bash
# Start Ollama
brew services start ollama

# Stop Ollama
brew services stop ollama

# Restart Ollama
brew services restart ollama

# Run Ollama manually (for debugging)
ollama serve
```

### Model Management
```bash
# Pull/update a model
ollama pull qwen2.5:14b

# Remove a model (free up space)
ollama rm qwen2.5:14b

# See model details
ollama show qwen2.5:14b
```

### Python Environment
```bash
# Activate virtual environment
source venv/bin/activate

# Deactivate virtual environment
deactivate

# Install new package
pip install <package-name>

# Update requirements.txt
pip freeze > requirements.txt
```

### Data Management
```bash
# Export campaign (from src/ directory)
python backup.py export

# Import campaign
python backup.py import ../data/backups/campaign.json

# Reset all data (CAREFUL!)
rm -rf data/chroma data/campaign.db data/images
```

### Testing
```bash
# Run all tests
source venv/bin/activate
pytest tests/

# Run specific test
pytest tests/test_storage.py

# Run with verbose output
pytest -v tests/
```

### Troubleshooting
```bash
# Check what's using port 7860
lsof -i :7860

# Kill process on port 7860
lsof -ti:7860 | xargs kill -9

# Check what's using port 11434 (Ollama)
lsof -i :11434

# View Ollama logs
brew services info ollama

# Check disk space
df -h .

# Check memory usage
vm_stat | head -n 10
```

## File Locations

| What | Where |
|------|-------|
| Models | `~/.ollama/models/` |
| Vector DB | `./data/chroma/` |
| SQLite DB | `./data/campaign.db` |
| Images | `./data/images/` |
| Backups | `./data/backups/` |
| Logs | Terminal output (no log files) |

## URLs

| Service | URL |
|---------|-----|
| Bob Web UI | http://localhost:7860 |
| Ollama API | http://localhost:11434 |

## Environment Variables (Optional)

```bash
# Use custom port for Gradio
export BOB_PORT=8080

# Use custom Ollama URL
export OLLAMA_HOST=http://localhost:11434

# Disable telemetry
export ANONYMIZED_TELEMETRY=False
```

## Keyboard Shortcuts (in Web UI)

| Action | Shortcut |
|--------|----------|
| Send message | Enter |
| New line in message | Shift+Enter |
| Clear chat | Click "Clear" button |
| Upload image | Click image icon |

## Performance Tips

### If Running Slow
```bash
# Use smaller model
ollama pull qwen2.5:7b
# Then edit src/config.py to use qwen2.5:7b

# Check memory pressure
vm_stat

# Close other apps
# Check Activity Monitor for memory hogs
```

### If Out of Disk Space
```bash
# Remove unused models
ollama list
ollama rm <unused-model>

# Clean old backups
rm data/backups/old-backup-*.json

# Clear Python cache
find . -type d -name __pycache__ -exec rm -r {} +
```

## Emergency Recovery

### Database Corrupted
```bash
# Restore from backup
rm data/campaign.db
rm -rf data/chroma
python src/backup.py import data/backups/latest.json
```

### Fresh Start (Keep Backups)
```bash
# Backup first!
python src/backup.py export

# Then reset
rm data/campaign.db
rm -rf data/chroma
./run.sh  # Reinitializes empty
```

### Complete Reinstall
```bash
# Backup data
cp -r data/ ~/Desktop/bob-backup/

# Remove everything
cd ..
rm -rf bob/

# Reinstall
git clone <your-repo> bob  # Or unzip fresh copy
cd bob
./install.sh

# Restore data
cp -r ~/Desktop/bob-backup/* data/
```

## Getting Help

1. Run verification: `./verify.sh`
2. Check README.md troubleshooting section
3. Review terminal error messages
4. Check Ollama is running: `curl http://localhost:11434/api/tags`
5. Ensure 32GB RAM available in Activity Monitor
