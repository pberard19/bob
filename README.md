# Bob - Local D&D Knowledge Agent

A fully local, open-source AI assistant for managing D&D campaign knowledge. Runs entirely on your Mac with no cloud dependencies or costs.

## Overview

Bob is an agentic chatbot that helps you:
- Store campaign knowledge (NPCs, locations, events, items, lore)
- Search semantically through your world-building notes ("find bartender" returns innkeeper)
- Track what players know vs. secret DM information
- Generate wiki-style views of your campaign world
- **Talk to Bob** — push-to-talk microphone input, spoken responses (Phase A complete)

**Everything runs locally. Zero cloud costs. Zero API calls after setup.**

## System Requirements

- **Mac with Apple Silicon** (M1/M2/M3 recommended)
- **16GB RAM minimum** (32GB recommended for comfortable performance)
- **~10GB disk space** for models and data
- **Python 3.10+**
- **portaudio** — `brew install portaudio` (required for microphone input)

## Quick Start

```bash
# 1. Install dependencies (15-30 minutes first time)
chmod +x install.sh
./install.sh

# 2. Verify installation
./scripts/verify.sh

# 3. Start Bob
./run.sh
```

Then open http://localhost:7860 in your browser.

## Project Structure

```
bob/
├── src/
│   ├── config.py           # Configuration (models, paths, settings)
│   ├── storage.py          # KnowledgeBase class (SQLite + ChromaDB)
│   ├── tools.py            # Tools (store, search, update, query, wiki)
│   ├── agent.py            # Intent classification agent (classify → execute)
│   ├── stt.py              # Speech-to-text (faster-whisper / Whisper)
│   └── tts.py              # Text-to-speech (piper-tts, en_GB northern_english_male)
│   └── ui.py               # Gradio web interface
│
├── tests/                  # Test suite (15 files, ~4300 lines)
│
├── scripts/
│   ├── run_all_tests.sh    # Master test runner
│   ├── run_ui.py           # UI launcher with CLI args (--port, --share)
│   ├── verify.sh           # Installation verification
│   └── clear_database.py   # Wipe all campaign data (destructive)
│
├── project_plan/
│   ├── BUILD_PLAN.md       # Phase roadmap
│   ├── BACKLOG.md          # Issue and idea backlog
│   └── ARCHITECTURE.md     # Architecture diagrams and layer reference
│
├── cli.py                  # Interactive command-line interface
├── run.sh                  # Primary launcher
├── install.sh              # Install dependencies and models
├── uninstall.sh            # Remove installation
├── requirements.txt        # Python dependencies
│
└── data/                   # Created at runtime (git-ignored)
    ├── chroma/             # Vector database
    ├── campaign.db         # SQLite database
    └── backups/            # JSON campaign exports
```

## Architecture

```
Web UI (Gradio) / CLI
        ↓
  Agent Layer — intent classification (llama3.1:8b via Ollama)
  (classifies message → search / store / update / list / wiki / clarify)
        ↓
   Tools Layer (store, search, update, query, wiki)
        ↓
   Storage Layer (KnowledgeBase)
        ↓
 ChromaDB (vectors) + SQLite (relations)
```

See `project_plan/ARCHITECTURE.md` for the full diagram and layer descriptions.

## Models

| Model | Purpose | Size |
|---|---|---|
| `llama3.1:8b` | Intent classification + chat | ~4.7 GB |
| `nomic-embed-text` | Semantic search embeddings | ~280 MB |
| `faster-whisper tiny` | Speech-to-text (STT) | ~75 MB |
| `en_GB-northern_english_male-medium` | Text-to-speech (TTS, piper) | ~60 MB |

## Usage

### Web UI

```bash
./run.sh
# Opens at http://localhost:7860
```

Tabs:
- **Chat** — Talk to Bob to store or retrieve knowledge; includes push-to-talk mic and voice response toggle
- **Entity Browser** — Search, add, edit, view, and delete entities
- **Wiki** — Generate markdown wiki pages from entities
- **About** — Project info

### CLI

```bash
python cli.py
```

Commands: `store`, `search`, `get`, `list`, `wiki`, `chat`, `help`, `exit`

### Example session

```
bob> store npc Grendel Ironfoot: A gruff bartender who runs The Rusty Nail in Silverwood
bob> store location The Rusty Nail: A cozy tavern in the town square, 20 rooms, secret basement
bob> search bartender
bob> list npc
bob> wiki npc_abc123...
```

## Running Tests

```bash
ulimit -n 4096
./scripts/run_all_tests.sh
```

Or run a specific file:

```bash
pytest tests/test_storage_read.py -v
```

## Data Management

### Backup

```python
from src.storage import KnowledgeBase
kb = KnowledgeBase()
kb.export_to_file('data/backups/my_campaign.json')
kb.close()
```

Or use the Entity Browser → the export option in the UI.

### Reset all data

```bash
python scripts/clear_database.py
```

## Configuration

Edit `src/config.py` to change models, ports, storage paths, and search limits. All settings can also be overridden with environment variables.

## Troubleshooting

**Ollama not running**
```bash
brew services start ollama
```

**Model not found**
```bash
ollama pull llama3.1:8b
ollama pull nomic-embed-text
```

**TTS smoke test** (verify voice works end-to-end)
```bash
python scripts/test_tts.py
```

**Tests failing with "too many open files"**
```bash
ulimit -n 4096
./scripts/run_all_tests.sh
```

**Port 7860 already in use**
```bash
lsof -ti:7860 | xargs kill -9
```

## Privacy

- 100% local — no data leaves your machine
- No telemetry — ChromaDB telemetry disabled
- Your data lives in `./data/` — back it up

## License

MIT License
