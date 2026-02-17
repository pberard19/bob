# Bob - Local D&D Knowledge Agent

A fully local, free, open-source AI assistant for managing D&D campaign knowledge. Runs entirely on your M1 Mac with no cloud dependencies or costs.

## Overview

Bob is an agentic chatbot that helps you:
- Store campaign knowledge (NPCs, locations, events, items, lore)
- Search semantically through your world-building notes
- Track what players know vs. secret DM information
- Process multimodal input (text, images, voice)
- Generate wiki-style views of your campaign world
- Future: Integrate with VTT tools (Foundry, Roll20)

## Architecture

```
Web UI (Gradio) → LangGraph Agent → Ollama LLMs
                                   ↓
                          Local Storage (ChromaDB + SQLite)
```

**Key Technologies:**
- **Ollama**: Local LLM server (Qwen2.5 14B + Qwen2-VL 7B)
- **ChromaDB**: Embedded vector database for semantic search
- **SQLite**: Structured data (relationships, metadata)
- **LangGraph**: Agent orchestration framework
- **Gradio**: Web UI for chat and wiki views

**Everything runs locally. Zero cloud costs. Zero API calls after setup.**

## System Requirements

- **Mac with Apple Silicon** (M1/M2/M3)
- **32GB RAM** (minimum 16GB for smaller models)
- **~20GB disk space** for models and data
- **macOS 12+**
- **Python 3.10+** (comes with macOS)

## Quick Start

```bash
# 1. Run installation script (15-30 minutes first time)
chmod +x install.sh
./install.sh

# 2. Verify installation
./verify.sh

# 3. Start Bob
./run.sh
```

Then open http://localhost:7860 in your browser.

## Project Structure

```
bob/
├── README.md                 # This file
├── install.sh               # Automated installation
├── verify.sh                # Installation verification
├── uninstall.sh             # Uninstall script
├── run.sh                   # Launch script
├── requirements.txt         # Python dependencies
│
├── data/                    # Local data (git-ignored)
│   ├── chroma/             # Vector database files
│   ├── campaign.db         # SQLite database
│   ├── images/             # Uploaded images
│   └── backups/            # Campaign exports
│
├── src/
│   ├── agent.py            # LangGraph agent orchestration
│   ├── tools.py            # Agent tools (store, search, wiki)
│   ├── storage.py          # ChromaDB + SQLite wrapper
│   ├── ui.py               # Gradio web interface
│   └── config.py           # Configuration settings
│
└── tests/
    └── test_storage.py     # Basic tests
```

## What Gets Installed

### System Tools
- **Homebrew** (if not present)
- **Ollama** (LLM server)

### LLM Models (downloaded via Ollama)
- `qwen2.5:14b` - Main reasoning model (~8GB)
- `qwen2-vl:7b` - Multimodal vision model (~5GB)
- `nomic-embed-text` - Embedding model (~1GB)

### Python Packages
- `gradio` - Web UI framework
- `langchain` + `langchain-community` - Agent framework
- `langgraph` - Agent orchestration
- `chromadb` - Vector database
- `sentence-transformers` - Additional embeddings
- `pillow` - Image processing
- `sqlalchemy` - SQLite ORM

## Installation Details

The `install.sh` script will:

1. **Check system requirements** (Mac, RAM, disk space)
2. **Install Homebrew** (if missing)
3. **Install Ollama** via Homebrew
4. **Download LLM models** (this takes 15-30 min on first run)
5. **Create Python virtual environment**
6. **Install Python dependencies**
7. **Create data directories**
8. **Initialize databases**

You can re-run `install.sh` safely - it skips already-installed components.

## Verification

Run `./verify.sh` to check:
- ✓ Ollama is running
- ✓ Models are downloaded
- ✓ Python environment is set up
- ✓ All dependencies installed
- ✓ Data directories exist
- ✓ Databases initialize correctly

## Running Tests

### Run All Tests
```bash
./run_all_tests.sh
```

This will:
- Check that Ollama is running
- Check that required models are available
- Run all 100+ tests across all phases
- Provide a summary of results

### Run Individual Phase Tests
```bash
./test_phase_1_2.sh  # Database initialization
./test_phase_1_3.sh  # Entity storage
./test_phase_1_4.sh  # Entity retrieval
./test_phase_1_5.sh  # Relationships
./test_phase_1_6.sh  # Backup & export
./test_phase_2_1.sh  # Store knowledge tool
./test_phase_2_2.sh  # Search knowledge tool
./test_phase_2_3.sh  # Query structured tool
./test_phase_2_4.sh  # Generate wiki tool
./test_phase_3_1.sh  # Agent setup
```

### Run Specific Test File
```bash
pytest tests/test_storage_read.py -v
```

## Architecture

For a detailed explanation of how Bob works, see:
- **[ARCHITECTURE.md](ARCHITECTURE.md)** - Complete system architecture with diagrams and data flow

Key components:
- **Storage Layer**: ChromaDB (vector) + SQLite (structured)
- **Tools Layer**: 4 LangChain tools for knowledge operations
- **Agent Layer**: Conversational AI with context management
- **CLI**: Interactive command-line interface

## Usage

### Starting Bob
```bash
./run.sh
```

This starts:
1. Ollama server (if not running)
2. Gradio web UI at http://localhost:7860

### Stopping Bob
- Press `Ctrl+C` in the terminal
- Or close the terminal window

### Chat Interface
- Type messages to store knowledge or ask questions
- Upload images for visual context
- Toggle "Player-known only" to filter secret info

### Wiki View
- Click "Wiki" tab to browse all stored knowledge
- Search, filter by type (NPC, Location, etc.)
- See relationship graphs

## Data Management

### Backup Your Campaign
```bash
# Backups stored in ./data/backups/
python src/backup.py export
```

### Reset Everything
```bash
# Careful! This deletes all knowledge
rm -rf data/chroma data/campaign.db data/images
./run.sh  # Reinitializes empty databases
```

### Move to Another Mac
```bash
# Copy entire project folder
cp -r bob ~/Dropbox/bob-backup

# On new Mac, just run:
./run.sh  # All data is in ./data/
```

## Troubleshooting

### "Ollama not found"
```bash
brew install ollama
ollama serve &
```

### "Model not found"
```bash
ollama pull qwen2.5:14b
ollama pull qwen2-vl:7b
ollama pull mistral:7b-instruct
```

### "Out of memory"
- Use smaller model: `ollama pull qwen2.5:7b`
- Close other apps
- Check Activity Monitor for memory usage

### "Port 7860 already in use"
```bash
# Kill existing Gradio process
lsof -ti:7860 | xargs kill -9
```

## Configuration

Edit `src/config.py` to customize:
- Model selection
- UI port
- Storage paths
- Agent behavior

## Development

### Running Tests
```bash
source venv/bin/activate
pytest tests/
```

### Adding New Tools
See `src/tools.py` for examples of agent tools.

## Privacy & Data

- **100% local**: No data leaves your Mac
- **No telemetry**: ChromaDB telemetry disabled
- **No tracking**: Ollama runs locally
- **Your data**: Everything in `./data/` - back it up!

## License

MIT License - Free for personal and commercial use

## Credits

Built with:
- [Ollama](https://ollama.com/) - Local LLM serving
- [ChromaDB](https://www.trychroma.com/) - Vector database
- [LangChain](https://www.langchain.com/) - Agent framework
- [Gradio](https://www.gradio.app/) - Web UI

## Support

This is a personal project. For issues:
1. Check `./verify.sh` output
2. Review logs in terminal
3. Ensure 32GB RAM available

Happy world-building! 🎲
